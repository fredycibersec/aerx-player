"""GStreamer audio player with ICY stream metadata support."""

import gi
gi.require_version('Gst', '1.0')
from gi.repository import Gst, GLib, GObject

from . import equalizer, netsafe
from aerx.i18n import _

Gst.init(None)


class Player(GObject.Object):
    """Playbin-based player that emits signals for UI updates."""

    __gsignals__ = {
        'metadata-changed': (GObject.SignalFlags.RUN_FIRST, None, (str, str, str)),
        'cover-data':       (GObject.SignalFlags.RUN_FIRST, None, (GObject.TYPE_PYOBJECT,)),
        'state-changed':    (GObject.SignalFlags.RUN_FIRST, None, (bool,)),
        'error':            (GObject.SignalFlags.RUN_FIRST, None, (str,)),
        # Emitted ~20 fps with a list of float magnitudes in dB (64 bands)
        'spectrum':         (GObject.SignalFlags.RUN_FIRST, None, (GObject.TYPE_PYOBJECT,)),
        # Emitted when the stream ends naturally (not on stop/pause)
        'eos':              (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    SPECTRUM_BANDS    = 40
    SPECTRUM_INTERVAL = 50_000_000   # 50 ms → 20 fps

    # Retraso mínimo (ms) aplicado a cada frame del espectro antes de
    # emitirlo. GST_QUERY_LATENCY (ver _refresh_output_latency) apenas
    # aporta nada aquí: ese mecanismo está pensado para fuentes "live"
    # (cámara/micrófono) y en un pipeline de solo audio no-live (como este,
    # incluso con streams de radio por red) suele devolver 0, aunque el
    # sink de audio (ALSA/Pulse/PipeWire) sí tenga su propio buffer de
    # salida real. Este valor fijo es una estimación razonable de ese
    # buffer + el jitter de red típico de un stream de radio; si el
    # espectro se sigue viendo desincronizado, ajustar este número.
    SPECTRUM_SYNC_FLOOR_MS = 150

    # Velocidades de reproducción admitidas (podcasts).
    MIN_RATE, MAX_RATE = 0.5, 3.0

    def __init__(self):
        super().__init__()
        self._playing = False
        self._volume = 0.8
        self._output_latency_ns = 0
        self._pending_spectrum_timers = set()
        self._rate = 1.0
        self._rate_pending = False
        self._eq_el = self._eq_preamp_el = None
        self._pipeline = Gst.ElementFactory.make('playbin', 'player')
        if not self._pipeline:
            raise RuntimeError("GStreamer playbin unavailable – install gstreamer1.0-plugins-base")
        self._pipeline.set_property('volume', self._volume)

        # Force audio-only flags: disable video, subtitles, vis; keep audio + soft-volume
        GST_PLAY_FLAG_AUDIO        = 0x00000002
        GST_PLAY_FLAG_SOFT_VOLUME  = 0x00000010
        self._pipeline.set_property('flags', GST_PLAY_FLAG_AUDIO | GST_PLAY_FLAG_SOFT_VOLUME)

        # Spectrum analyser (passthrough + FFT messages)
        self._spectrum_el = Gst.ElementFactory.make('spectrum', 'spectrum')
        if self._spectrum_el:
            self._spectrum_el.set_property('post-messages', True)
            self._spectrum_el.set_property('bands',    self.SPECTRUM_BANDS)
            self._spectrum_el.set_property('threshold', -80)
            self._spectrum_el.set_property('interval',  self.SPECTRUM_INTERVAL)
        audio_filter = self._build_audio_filter()
        if audio_filter is not None:
            self._pipeline.set_property('audio-filter', audio_filter)

        bus = self._pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect('message::tag',           self._on_tag)
        bus.connect('message::eos',           self._on_eos)
        bus.connect('message::error',         self._on_error)
        bus.connect('message::buffering',     self._on_buffering)
        bus.connect('message::element',       self._on_element_msg)
        bus.connect('message::state-changed', self._on_state_changed)

    def _build_audio_filter(self):
        """Cadena de filtros de audio de playbin: scaletempo (cambiar la
        velocidad sin cambiar el tono; a 1× no toca el audio), el ecualizador
        (con su atenuación previa) y el analizador de espectro, que así dibuja
        el sonido ya ecualizado. Cada elemento es opcional: si falta un
        plugin, se sigue sin él."""
        elements = []
        tempo = Gst.ElementFactory.make('scaletempo', 'tempo')
        if tempo:
            elements.append(tempo)
            for name in ('audioconvert', 'audioresample'):
                el = Gst.ElementFactory.make(name)
                if el:
                    elements.append(el)
        eq = Gst.ElementFactory.make('equalizer-10bands', 'equalizer')
        preamp = Gst.ElementFactory.make('volume', 'eq-preamp')
        convert = Gst.ElementFactory.make('audioconvert', 'eq-convert')
        if eq and preamp and convert:
            # Con todas las bandas a 0 dB el ecualizador pasa el audio intacto.
            elements += [convert, preamp, eq]
            self._eq_el, self._eq_preamp_el = eq, preamp
        if self._spectrum_el:
            elements.append(self._spectrum_el)
        if not elements:
            return None
        if len(elements) == 1:
            return elements[0]
        fbin = Gst.Bin.new('audio-filters')
        for el in elements:
            fbin.add(el)
        for a, b in zip(elements, elements[1:]):
            a.link(b)
        fbin.add_pad(Gst.GhostPad.new('sink', elements[0].get_static_pad('sink')))
        fbin.add_pad(Gst.GhostPad.new('src', elements[-1].get_static_pad('src')))
        return fbin

    # ── Public API ────────────────────────────────────────────────────────────

    def play(self, uri: str, rate: float = 1.0):
        """Reproduce `uri`. `rate` es la velocidad (podcasts); se aplica en
        cuanto el stream está listo."""
        # GStreamer abre casi cualquier esquema (smb://, sftp://, dvb://…):
        # solo se le pasan streams http(s) y ficheros locales file://.
        if not netsafe.is_playable_uri(uri):
            self.stop()
            GLib.idle_add(self.emit, 'error', _('Dirección no permitida: solo se reproducen '
                                                'URLs http/https y archivos locales.'))
            return
        self._pipeline.set_state(Gst.State.NULL)
        self._pipeline.set_property('uri', uri)
        self._pipeline.set_property('volume', self._volume)
        self._rate = self._clamp_rate(rate)
        self._rate_pending = self._rate != 1.0
        self._pipeline.set_state(Gst.State.PLAYING)
        # Evita que un frame del espectro de la pista anterior, ya en
        # camino, llegue tarde y se pinte encima de la nueva.
        self._cancel_pending_spectrum()

    def stop(self):
        self._pipeline.set_state(Gst.State.NULL)
        self._playing = False   # sync update so toggle_pause() is correct immediately
        self._cancel_pending_spectrum()

    def toggle_pause(self):
        if self._playing:
            self._pipeline.set_state(Gst.State.PAUSED)
        else:
            self._pipeline.set_state(Gst.State.PLAYING)

    @property
    def is_playing(self) -> bool:
        return self._playing

    @property
    def has_media(self) -> bool:
        """True si hay algo cargado (reproduciendo o en pausa), no detenido."""
        _ret, state, _pending = self._pipeline.get_state(0)
        return state in (Gst.State.PAUSED, Gst.State.PLAYING)

    def set_volume(self, vol: float):
        self._volume = max(0.0, min(1.0, vol))
        self._pipeline.set_property('volume', self._volume)

    def get_volume(self) -> float:
        return self._volume

    def get_position(self) -> tuple:
        """Return (position_ns, duration_ns); -1 when unknown."""
        ok1, pos = self._pipeline.query_position(Gst.Format.TIME)
        ok2, dur = self._pipeline.query_duration(Gst.Format.TIME)
        return (pos if ok1 else -1, dur if ok2 else -1)

    def seek(self, pos_ns: int):
        # seek_simple() volvería a 1×: se pasa la velocidad actual.
        self._seek(pos_ns, Gst.SeekFlags.FLUSH | Gst.SeekFlags.KEY_UNIT)

    def skip(self, seconds: float) -> int | None:
        """Avanza (o retrocede, si es negativo) `seconds` segundos.
        Devuelve la posición de destino en ns, o None si no se pudo."""
        pos, dur = self.get_position()
        if pos < 0:
            return None
        target = pos + int(seconds * Gst.SECOND)
        if dur > 0:
            target = min(target, dur - Gst.SECOND)
        target = max(0, target)
        self._seek(target, Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE)
        return target

    @classmethod
    def _clamp_rate(cls, rate: float) -> float:
        return round(max(cls.MIN_RATE, min(cls.MAX_RATE, float(rate))), 2)

    @property
    def eq_available(self) -> bool:
        return self._eq_el is not None

    def set_equalizer(self, gains=None):
        """Ganancias en dB de las 10 bandas; None (o todo a 0) lo desactiva.
        Se aplica en caliente, sin cortar el audio."""
        if self._eq_el is None:
            return
        gains = equalizer.clamp_gains(gains or equalizer.FLAT)
        for i, g in enumerate(gains):
            self._eq_el.set_property(f'band{i}', g)
        self._eq_preamp_el.set_property('volume', equalizer.preamp_factor(gains))

    def get_rate(self) -> float:
        return self._rate

    def set_rate(self, rate: float):
        """Cambia la velocidad sin cortar ni mover la posición."""
        self._rate = self._clamp_rate(rate)
        if self.has_media:
            self._apply_rate()
        else:
            self._rate_pending = self._rate != 1.0

    def _apply_rate(self):
        pos, _dur = self.get_position()
        if pos < 0:
            self._rate_pending = True
            return
        self._rate_pending = False
        self._seek(pos, Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE)

    def _seek(self, pos_ns: int, flags):
        self._pipeline.seek(self._rate, Gst.Format.TIME, flags,
                            Gst.SeekType.SET, pos_ns, Gst.SeekType.NONE, -1)

    def dispose(self):
        self._pipeline.set_state(Gst.State.NULL)
        self._cancel_pending_spectrum()

    # ── GStreamer bus callbacks ────────────────────────────────────────────────

    def _on_tag(self, _bus, message):
        tags = message.parse_tag()

        def _get(key):
            ok, val = tags.get_string(key)
            return val if ok else ''

        title  = _get('title') or _get('organization')
        artist = _get('artist')
        album  = _get('album')

        if title or artist or album:
            GLib.idle_add(self.emit, 'metadata-changed', title, artist, album)

        # Embedded cover art
        ok, sample = tags.get_sample('image')
        if ok and sample:
            buf = sample.get_buffer()
            ok2, minfo = buf.map(Gst.MapFlags.READ)
            if ok2:
                data = bytes(minfo.data)
                buf.unmap(minfo)
                GLib.idle_add(self.emit, 'cover-data', data)

    def _on_eos(self, _bus, _msg):
        self._playing = False
        GLib.idle_add(self.emit, 'state-changed', False)
        GLib.idle_add(self.emit, 'eos')

    def _on_buffering(self, _bus, message):
        pct = message.parse_buffering()
        if pct < 100:
            self._pipeline.set_state(Gst.State.PAUSED)
        else:
            self._pipeline.set_state(Gst.State.PLAYING)

    def _on_error(self, _bus, message):
        err, dbg = message.parse_error()
        # Translate the most common ICY/stream errors to Spanish
        msg = str(err)
        if 'Could not determine type' in msg or 'not enough data' in msg.lower():
            msg = _('No se pudo determinar el tipo de stream. La emisora puede estar caída o la URL puede haber cambiado.')
        elif 'Could not connect' in msg or 'Connection refused' in msg:
            msg = _('No se pudo conectar a la emisora. Comprueba tu conexión a internet.')
        elif 'Not found' in msg or '404' in msg:
            msg = _('La URL del stream no existe (404). La emisora puede haber cambiado de dirección.')
        GLib.idle_add(self.emit, 'error', msg)

    # PyGObject cannot auto-convert GstValueArray/GstValueList to Python lists,
    # so we parse the structure's canonical string representation instead.
    # Format: magnitude=(float){ -13.4, -18.6, ... };
    _MAG_RE = __import__('re').compile(r'magnitude=[^{]*\{([^}]+)\}')
    _NUM_RE = __import__('re').compile(r'-?\d+\.?\d*(?:e[+-]?\d+)?')

    def _on_element_msg(self, _bus, message):
        s = message.get_structure()
        if not s or s.get_name() != 'spectrum':
            return
        m = self._MAG_RE.search(s.to_string())
        if not m:
            return
        mags = [float(v) for v in self._NUM_RE.findall(m.group(1))]
        if not mags:
            return
        delay_ms = max(self.SPECTRUM_SYNC_FLOOR_MS,
                       min(500, self._output_latency_ns // 1_000_000))

        # No se puede pasar el propio id de GLib.timeout_add() a su propio
        # callback, así que se captura en un dict mutable para que el
        # callback pueda quitarse solo de _pending_spectrum_timers al
        # disparar (si no, la lista de pendientes crecería sin límite
        # durante una reproducción larga).
        holder = {}

        def _fire():
            self._pending_spectrum_timers.discard(holder.get('id'))
            self.emit('spectrum', mags)
            return GLib.SOURCE_REMOVE

        holder['id'] = GLib.timeout_add(delay_ms, _fire)
        self._pending_spectrum_timers.add(holder['id'])

    def _cancel_pending_spectrum(self):
        """Cancela los frames del espectro ya programados pero aún sin
        emitir — necesario al parar/cambiar de pista (para que no lleguen
        tarde y pinten datos obsoletos encima de la nueva reproducción) y
        al cambiar el retraso a mitad de stream (para que no se desordenen
        frames programados con retrasos distintos)."""
        for source_id in self._pending_spectrum_timers:
            GLib.source_remove(source_id)
        self._pending_spectrum_timers.clear()

    def _on_state_changed(self, _bus, message):
        if message.src is self._pipeline:
            _old, new, _pending = message.parse_state_changed()
            self._playing = new == Gst.State.PLAYING
            if self._playing:
                self._refresh_output_latency()
                if self._rate_pending:
                    self._apply_rate()
            GLib.idle_add(self.emit, 'state-changed', self._playing)

    def _refresh_output_latency(self):
        """El elemento `spectrum` analiza el audio justo tras decodificar,
        antes del buffer del sink (ALSA/Pulse/PipeWire) — sin compensar
        esto, el espectrograma se "adelanta" a lo que realmente se oye.
        Se consulta la latencia real del pipeline (estándar de GStreamer
        para estos casos) y se usa para retrasar la emisión de cada frame."""
        query = Gst.Query.new_latency()
        if self._pipeline.query(query):
            _live, min_latency, _max_latency = query.parse_latency()
            if (min_latency and min_latency != Gst.CLOCK_TIME_NONE
                    and min_latency != self._output_latency_ns):
                self._output_latency_ns = min_latency
                # Si hay frames ya programados con el retraso anterior,
                # cancelarlos evita que lleguen desordenados respecto a los
                # que se programen a partir de ahora con el retraso nuevo.
                self._cancel_pending_spectrum()
