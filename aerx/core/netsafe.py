"""Validaciones de seguridad para datos que llegan de fuera: URLs de
emisoras/podcasts/imágenes, ficheros importados, extensiones de descarga e
imágenes a decodificar.

Todo lo de aquí es puro Python (sin GTK) para poder probarlo con pytest.
"""

from __future__ import annotations

import posixpath
import urllib.parse

from aerx.i18n import _

# ── URLs remotas ──────────────────────────────────────────────────────────────

# Solo http/https. GStreamer (playbin) y urllib aceptan también file://,
# smb://, sftp://… — una emisora importada o un feed manipulado podrían
# usarlos para leer ficheros locales o tocar recursos de la red interna.
REMOTE_SCHEMES = ('http', 'https')
MAX_URL_LEN = 2048


def is_remote_url(url) -> bool:
    """True si `url` es una URL http(s) con host y de longitud razonable."""
    if not isinstance(url, str) or not url or len(url) > MAX_URL_LEN:
        return False
    if any(c in url for c in '\r\n\t\x00') or url != url.strip():
        return False
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    return parts.scheme.lower() in REMOTE_SCHEMES and bool(parts.hostname)


def require_remote(url) -> str:
    """Devuelve `url` si es http(s); si no, lanza ValueError."""
    if not is_remote_url(url):
        raise ValueError(_('URL no permitida (solo http/https)'))
    return url


# ── URIs que puede abrir el reproductor ───────────────────────────────────────

def is_playable_uri(uri) -> bool:
    """URIs que se le permiten a GStreamer: streams http(s) y ficheros locales
    (file://, usado para la música local y los episodios descargados). La
    decisión de *qué* fichero local se abre la toma siempre la app, nunca un
    dato remoto: las emisoras y los episodios remotos pasan antes por
    is_remote_url()."""
    if is_remote_url(uri):
        return True
    if not isinstance(uri, str) or len(uri) > 8192:
        return False
    try:
        parts = urllib.parse.urlsplit(uri)
    except ValueError:
        return False
    return parts.scheme == 'file' and parts.netloc in ('', 'localhost') and bool(parts.path)


# ── Emisoras (añadidas a mano, importadas o de Radio Browser) ────────────────

_MAX_FIELD = 200
_MAX_IMPORT_STATIONS = 5000
MAX_IMPORT_BYTES = 5 * 1024 * 1024


def _short_text(value, limit: int = _MAX_FIELD) -> str:
    if value is None:
        return ''
    if not isinstance(value, (str, int, float)):
        return ''
    text = ' '.join(str(value).split())  # sin saltos de línea ni tabuladores
    return text[:limit]


def sanitize_station(raw) -> dict | None:
    """Normaliza un dict de emisora. None si no es válida (no es un dict o la
    URL no es http(s)). Los campos de texto se recortan; el favicon inválido
    se descarta (sin invalidar la emisora)."""
    if not isinstance(raw, dict):
        return None
    url = raw.get('url')
    if isinstance(url, str):
        url = url.strip()
    if not is_remote_url(url):
        return None
    favicon = raw.get('favicon', '')
    if not is_remote_url(favicon):
        favicon = ''
    bitrate = raw.get('bitrate', '')
    try:
        bitrate = str(int(bitrate)) if str(bitrate).strip() else ''
    except (TypeError, ValueError):
        bitrate = ''
    station = {
        'name':        _short_text(raw.get('name')) or urllib.parse.urlsplit(url).hostname,
        'url':         url,
        'favicon':     favicon,
        'genre':       _short_text(raw.get('genre')),
        'bitrate':     bitrate,
        'description': _short_text(raw.get('description')),
    }
    # Logo alternativo de las emisoras preconfiguradas.
    if is_remote_url(raw.get('favicon_url')):
        station['favicon_url'] = raw['favicon_url']
    return station


def sanitize_station_list(data) -> list[dict]:
    """Para el JSON de importar favoritos: lista de emisoras válidas (como
    mucho _MAX_IMPORT_STATIONS). Lanza ValueError si no es una lista."""
    if not isinstance(data, list):
        raise ValueError(_('el fichero no contiene una lista de emisoras'))
    out = []
    for item in data[:_MAX_IMPORT_STATIONS]:
        st = sanitize_station(item)
        if st:
            out.append(st)
    return out


# ── Descargas de episodios ────────────────────────────────────────────────────

AUDIO_EXTS = {'.mp3', '.m4a', '.aac', '.ogg', '.oga', '.opus', '.flac', '.wav', '.mp4'}


def safe_audio_ext(url, default: str = '.mp3') -> str:
    """Extensión del episodio a partir de la URL, solo si es de audio
    conocida; si no, `default` (evita guardar un .desktop o un .sh)."""
    try:
        path = urllib.parse.urlsplit(url or '').path
    except ValueError:
        return default
    ext = posixpath.splitext(path)[1].lower()
    return ext if ext in AUDIO_EXTS else default


# ── Enlace de descarga de actualizaciones ─────────────────────────────────────

def is_trusted_release_url(url, repo: str) -> bool:
    """El enlace que se abre desde el aviso de actualización tiene que ser del
    propio repositorio en GitHub (página de releases o asset de una release)."""
    if not is_remote_url(url):
        return False
    parts = urllib.parse.urlsplit(url)
    return (parts.scheme == 'https' and parts.hostname == 'github.com'
            and parts.path.startswith(f'/{repo}/releases'))


# ── Imágenes ──────────────────────────────────────────────────────────────────

# Carátulas y logos se decodifican con gdk-pixbuf, que trae cargadores para
# formatos poco usados (TGA, XPM, ANI, TIFF, QTIF…) con historial de CVEs.
# Solo se le pasan los formatos habituales, reconocidos por su firma.
MAX_IMAGE_BYTES = 12 * 1024 * 1024
MAX_IMAGE_SIDE  = 6000


def image_kind(data) -> str | None:
    """'png' | 'jpeg' | 'webp' | 'gif' | 'ico' según la firma, o None."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        return None
    head = bytes(data[:16])
    if head.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'png'
    if head.startswith(b'\xff\xd8\xff'):
        return 'jpeg'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return 'webp'
    if head[:6] in (b'GIF87a', b'GIF89a'):
        return 'gif'
    if head[:4] == b'\x00\x00\x01\x00':   # favicons .ico (logos de emisoras)
        return 'ico'
    return None


def is_safe_image(data) -> bool:
    return (image_kind(data) is not None
            and 0 < len(data) <= MAX_IMAGE_BYTES)
