"""Grabación de la radio a archivo, sin GTK.

Abre una conexión propia al stream pidiendo los metadatos ICY
(`Icy-MetaData: 1`) y guarda el audio tal cual llega, sin recodificar. Como
los títulos vienen intercalados en el propio stream, el corte entre canciones
cae justo en el byte en que la emisora cambia el título: no se pierde ni se
duplica audio. MP3 y AAC (ADTS) se pueden partir en cualquier punto porque el
decodificador se resincroniza en la trama siguiente; Ogg/FLAC no, así que
esos se graban en un solo archivo.
"""

import datetime
import logging
import re
import threading
import time
from pathlib import Path
from typing import Callable

from aerx.i18n import _

from . import netsafe

log = logging.getLogger(__name__)

# Tipo de contenido → (extensión, se puede partir por canción)
_FORMATS = {
    'audio/mpeg':      ('.mp3', True),
    'audio/mp3':       ('.mp3', True),
    'audio/aac':       ('.aac', True),
    'audio/aacp':      ('.aac', True),
    'audio/x-aac':     ('.aac', True),
    'audio/ogg':       ('.ogg', False),
    'application/ogg': ('.ogg', False),
    'audio/opus':      ('.opus', False),
    'audio/flac':      ('.flac', False),
}
_EXT_FALLBACK = {'.mp3': ('.mp3', True), '.aac': ('.aac', True),
                 '.ogg': ('.ogg', False), '.opus': ('.opus', False)}
_NOT_RECORDABLE = ('mpegurl', 'scpls', 'x-mpegurl', 'vnd.apple', 'text/', 'html')

_TITLE_RE = re.compile(rb"StreamTitle='(.*?)';", re.S)
_BAD_CHARS = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|]+')
MAX_NAME = 120
MAX_NAME_BYTES = 200
MAX_RETRIES = 3


class RecordingError(Exception):
    pass


def safe_filename(text: str, limit: int = MAX_NAME) -> str:
    """Nombre de archivo válido en Linux, Windows y FAT: sin separadores ni
    caracteres reservados, sin puntos o espacios al principio/final."""
    name = _BAD_CHARS.sub(' ', text or '')
    name = ' '.join(name.split()).strip(' .')[:limit]
    # Linux limita el nombre a 255 bytes: con títulos en CJK o emojis,
    # 120 caracteres pueden pasarse. Se deja sitio para « (n)» y la extensión.
    while len(name.encode('utf-8')) > MAX_NAME_BYTES:
        name = name[:-1]
    return name.rstrip(' .') or _('sin título')


def format_for(content_type: str, url: str = '') -> tuple[str, bool]:
    """(extensión, se puede partir) para el Content-Type del stream.
    Lanza RecordingError si es una lista de reproducción, HLS o HTML."""
    ctype = (content_type or '').split(';')[0].strip().lower()
    if any(bad in ctype for bad in _NOT_RECORDABLE):
        raise RecordingError(_('esta emisora no emite un stream que se pueda grabar'))
    if ctype in _FORMATS:
        return _FORMATS[ctype]
    suffix = Path(url.split('?')[0]).suffix.lower()
    if suffix in _EXT_FALLBACK:
        return _EXT_FALLBACK[suffix]
    if ctype.startswith('audio/'):
        # La extensión la propone el servidor: solo se aceptan las de audio,
        # para no dejar en la carpeta de música un «.desktop» o un «.sh».
        ext = '.' + safe_filename(ctype[6:], 8).lower()
        if ext in netsafe.AUDIO_EXTS:
            return ext, False
    raise RecordingError(_('formato no reconocido ({content_type})').format(
        content_type=ctype or _('desconocido')))


def parse_stream_title(block: bytes) -> str | None:
    """Título de un bloque de metadatos ICY; None si el bloque no lo trae."""
    m = _TITLE_RE.search(block)
    if not m:
        return None
    raw = m.group(1)
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        text = raw.decode('latin-1')
    return ' '.join(text.split())


class IcyDemuxer:
    """Separa audio y metadatos de un stream ICY con `icy-metaint`.

    feed(datos) devuelve una lista de ('audio', bytes) y ('title', str) en el
    orden en que aparecen, así el corte cae en el sitio exacto."""

    def __init__(self, metaint: int):
        self.metaint = metaint
        self._audio_left = metaint
        self._meta_left = None   # None: leyendo audio; int: bytes de metadatos
        self._meta = bytearray()

    def feed(self, data: bytes) -> list[tuple[str, object]]:
        out = []
        view = memoryview(data)
        while view:
            if self._meta_left is None:
                if self._audio_left == 0:
                    # Byte de longitud: tamaño del bloque = valor × 16.
                    self._meta_left = view[0] * 16
                    self._meta.clear()
                    view = view[1:]
                    if self._meta_left == 0:
                        self._meta_left = None
                        self._audio_left = self.metaint
                    continue
                take = min(self._audio_left, len(view))
                out.append(('audio', bytes(view[:take])))
                self._audio_left -= take
                view = view[take:]
            else:
                take = min(self._meta_left, len(view))
                self._meta += view[:take]
                self._meta_left -= take
                view = view[take:]
                if self._meta_left == 0:
                    title = parse_stream_title(bytes(self._meta))
                    if title is not None:
                        out.append(('title', title))
                    self._meta_left = None
                    self._audio_left = self.metaint
        return out


class StreamRecorder:
    """Graba `url` en `out_dir` en un hilo propio.

    on_event(kind, info) se llama desde ese hilo:
      'track'   info={'path', 'title'}  — empieza un archivo nuevo
      'error'   info={'message'}        — la grabación se detiene
      'stopped' info={'files', 'bytes', 'seconds'}
    """

    CHUNK = 16 * 1024

    def __init__(self, url: str, out_dir: Path, station: str,
                 on_event: Callable[[str, dict], None], split: bool = True,
                 session=None, clock=time.monotonic):
        netsafe.require_remote(url)
        self.url = url
        self.out_dir = Path(out_dir)
        self.station = station or 'Radio'
        self.split = split
        self._on_event = on_event
        self._session = session
        self._clock = clock
        self._stop = threading.Event()
        self._thread = None
        self._file = None
        self._ext = '.mp3'
        self._title = ''
        self.files: list[Path] = []
        self.bytes_written = 0
        self._started = None

    # ── API ───────────────────────────────────────────────────────────────

    def start(self):
        self._started = self._clock()
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name='aerx-recorder')
        self._thread.start()

    def stop(self, wait: float = 0):
        self._stop.set()
        if wait and self._thread:
            self._thread.join(wait)

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    @property
    def elapsed(self) -> float:
        return 0.0 if self._started is None else self._clock() - self._started

    @property
    def current_title(self) -> str:
        return self._title

    # ── hilo ──────────────────────────────────────────────────────────────

    def _run(self):
        error = None
        try:
            self._loop()
        except RecordingError as exc:
            error = str(exc)
        except OSError as exc:  # disco lleno, sin permisos…
            error = _('no se pudo escribir la grabación ({error})').format(
                error=exc.strerror or exc)
        except Exception as exc:  # noqa: BLE001 — se informa al usuario
            log.warning('Grabación interrumpida', exc_info=True)
            error = str(exc)
        finally:
            self._close_file()
        if error and not self._stop.is_set():
            self._emit('error', {'message': error})
        self._emit('stopped', {'files': list(self.files),
                               'bytes': self.bytes_written,
                               'seconds': self.elapsed})

    def _loop(self):
        retries = 0
        while not self._stop.is_set():
            got_audio = self._record_once()
            if self._stop.is_set():
                return
            # Corte de la emisora: reintenta como el reproductor (2, 4, 8 s)
            # y sigue en el mismo archivo.
            retries = 0 if got_audio else retries + 1
            if retries >= MAX_RETRIES:
                raise RecordingError(_('la emisora dejó de responder'))
            if self._stop.wait(2 ** (retries + 1)):
                return

    def _session_get(self):
        if self._session is None:
            import requests
            self._session = requests.Session()
            self._session.headers['User-Agent'] = 'AERxPlayer (grabación)'
        return self._session.get(self.url, stream=True, timeout=15,
                                 headers={'Icy-MetaData': '1'})

    def _record_once(self) -> bool:
        """Una conexión. True si llegó audio (el corte no cuenta como fallo
        seguido)."""
        try:
            resp = self._session_get()
        except Exception as exc:  # noqa: BLE001
            log.info('Grabación: no se pudo conectar (%s)', exc)
            return False
        got_audio = False
        with resp:
            if resp.status_code >= 400:
                raise RecordingError(_('la emisora respondió {status}').format(
                    status=resp.status_code))
            netsafe.require_remote(resp.url or self.url)
            ext, splittable = format_for(resp.headers.get('Content-Type', ''), self.url)
            self._ext = ext
            split = self.split and splittable
            try:
                metaint = int(resp.headers.get('icy-metaint') or 0)
            except ValueError:
                metaint = 0
            demux = IcyDemuxer(metaint) if metaint > 0 else None
            # Hasta el primer bloque de metadatos (≤ metaint bytes) no se
            # sabe qué suena: se retiene ese audio para nombrar bien el archivo.
            pending = bytearray()
            waiting_title = demux is not None and self._file is None
            try:
                for chunk in resp.iter_content(self.CHUNK):
                    if self._stop.is_set():
                        break
                    events = demux.feed(chunk) if demux else [('audio', chunk)]
                    for kind, value in events:
                        if kind == 'title':
                            if waiting_title:
                                waiting_title = False
                                self._new_file(value)
                                self._write(pending)
                                pending.clear()
                            elif value and value != self._title:
                                if split:
                                    self._new_file(value)
                                else:
                                    self._title = value
                        elif waiting_title:
                            pending += value
                            if len(pending) > max(metaint, 1) * 2:
                                waiting_title = False   # no manda títulos
                                self._new_file('')
                                self._write(pending)
                                pending.clear()
                        else:
                            if self._file is None:
                                self._new_file('')
                            self._write(value)
                            got_audio = True
            except RecordingError:
                raise
            except OSError as exc:
                if not _is_net(exc):   # disco lleno, permisos: no reintentar
                    raise
                log.info('Grabación: stream cortado (%s)', exc)
            except Exception as exc:  # noqa: BLE001 — errores de requests/urllib3
                log.info('Grabación: stream cortado (%s)', exc)
            if pending:
                if self._file is None:
                    self._new_file('')
                self._write(pending)
                got_audio = True
        return got_audio

    # ── archivos ──────────────────────────────────────────────────────────

    def _new_file(self, title: str):
        self._close_file()
        self._title = title
        folder = self.out_dir / safe_filename(self.station, 60)
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now().strftime('%Y-%m-%d %H.%M.%S')
        label = safe_filename(f'{stamp} - {title}' if title else f'{stamp} - {self.station}')
        path = folder / f'{label}{self._ext}'
        n = 2
        while path.exists():
            path = folder / f'{label} ({n}){self._ext}'
            n += 1
        self._file = open(path, 'xb')
        self.files.append(path)
        self._emit('track', {'path': path, 'title': title})

    def _write(self, data):
        if data:
            self._file.write(data)
            self.bytes_written += len(data)

    def _close_file(self):
        if self._file is not None:
            try:
                self._file.close()
            except OSError:
                log.debug('Error al cerrar la grabación', exc_info=True)
            self._file = None

    def _emit(self, kind, info):
        try:
            self._on_event(kind, info)
        except Exception:  # noqa: BLE001
            log.debug('Error en el callback de grabación', exc_info=True)


def _is_net(exc: Exception) -> bool:
    """OSError de red (conexión reiniciada…), no de disco."""
    import errno
    return isinstance(exc, OSError) and exc.errno in (
        errno.ECONNRESET, errno.ECONNABORTED, errno.EPIPE, errno.ETIMEDOUT, None)
