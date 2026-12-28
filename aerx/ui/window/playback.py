"""Reproducción: radio con reconexión, pistas, modos y señales del Player."""

import logging
import threading
import urllib.parse
from pathlib import Path

from gi.repository import (
    Gtk, Adw, Gst, GLib,
)

from aerx.ui.rows import GenreHeaderRow, Mp3Row, StationRow
from aerx.ui.common import a11y_value, _pixbuf_from_bytes
from aerx.formatting import fmt_time
from aerx.core import radio_browser
from aerx.storage import save_config
from aerx.i18n import _
from aerx.ui.window.speed import SKIP_BACK_S, SKIP_FORWARD_S

log = logging.getLogger('aerx')



class PlaybackMixin:
    # ── Play mode ──────────────────────────────────────────────────────────────

    _PLAY_MODES = [
        ('sequential', 'm3-playlist-play-symbolic', _('Modo: Secuencial')),
        ('repeat',     'm3-repeat-symbolic',      _('Modo: Repetir lista')),
        ('shuffle',    'm3-shuffle-symbolic',     _('Modo: Aleatorio')),
    ]
    def _on_toggle_play_mode(self, _btn):
        names = [m[0] for m in self._PLAY_MODES]
        idx = (names.index(self._play_mode) + 1) % len(self._PLAY_MODES)
        _mode, icon, label = self._PLAY_MODES[idx]
        self._play_mode = _mode
        self._mpris_update()
        self._mode_btn.set_icon_name(icon)
        self._mode_btn.set_tooltip_text(label)
        self._config['play_mode'] = _mode
        threading.Thread(target=lambda: save_config(self._config), daemon=True).start()
        toast = Adw.Toast(use_markup=False, title=label)
        toast.set_timeout(1)
        self._toast_overlay.add_toast(toast)
    # ── Playback event handlers ────────────────────────────────────────────────

    def _on_station_activated(self, _listbox, row, autoplay: bool = True):
        if isinstance(row, GenreHeaderRow):
            row.toggle()
            return
        if not isinstance(row, StationRow):
            return
        self._current_track_index = self._row_index(self._radio_list, row)
        self._is_radio        = True
        self._current_station = row.station
        self._current_file    = None
        self._current_episode = None
        self._pending_uri     = None
        self._remember_session({'kind': 'radio', 'url': row.station.get('url', '')})
        self._title_label.set_text(row.station.get('name', ''))
        self._artist_label.set_text(row.station.get('description', ''))
        self._album_label.set_text(row.station.get('genre', ''))
        self._set_radio_mode(True)
        if autoplay:
            self._start_radio(row.station)
        else:
            self._update_play_buttons(False)
        self._update_meta_chips({
            _('Bitrate'): f"{row.station.get('bitrate', '')}kbps",
        })

        if row.logo_bytes:
            self._set_cover_from_bytes(row.logo_bytes)
        else:
            self._current_cover_data = None
            self._apply_cover_pixbuf(None, 'm3-radio-symbolic')
            favicon = row.station.get('favicon', '')
            if favicon and favicon.startswith('http'):
                radio_browser.fetch_image(
                    favicon,
                    lambda data, err, r=row: self._on_station_logo(data, r),
                )
    def _on_mp3_activated(self, _listbox, row, autoplay: bool = True):
        if not isinstance(row, Mp3Row):
            return
        self._current_episode = None
        self._remember_session({'kind': 'file', 'path': row.path})
        self._current_track_index = self._row_index(self._mp3_list, row)
        self._is_radio        = False
        self._radio_live      = False
        self._current_file    = row.path
        self._current_mp3_row = row
        self._current_station = None
        self._title_label.set_text(row.tags.get('title') or Path(row.path).stem)
        self._artist_label.set_text(row.tags.get('artist', ''))
        self._album_label.set_text(row.tags.get('album', ''))
        self._set_radio_mode(False)

        cover = row.tags.get('cover_data')
        self._current_cover_data = cover
        pb = _pixbuf_from_bytes(cover, 160) if cover else None
        self._apply_cover_pixbuf(pb, 'm3-music-note-symbolic')

        uri = 'file://' + urllib.parse.quote(row.path)
        if autoplay:
            self._pending_uri = None
            self._player.play(uri)
        else:
            # Sesión restaurada: queda preparada y suena al pulsar Play.
            self._pending_uri = uri
            self._update_play_buttons(False)
        chips = {}
        if row.tags.get('album'): chips[_('Álbum')] = row.tags['album']
        if row.tags.get('track'): chips[_('Pista')] = row.tags['track']
        self._update_meta_chips(chips)
    def _on_play_pause(self, _btn):
        if self._pending_uri and not self._is_radio:
            uri, self._pending_uri = self._pending_uri, None
            self._player.play(uri)
            return
        if self._is_radio and self._current_station:
            # Un stream en directo no admite búsquedas: si se deja en pausa
            # un rato, el servidor corta la conexión y al reanudar falla.
            # Por eso en radio el botón detiene y, al volver a pulsarlo,
            # reconecta desde cero al punto en directo.
            if self._radio_live:
                self._stop_radio()
            else:
                self._start_radio(self._current_station)
            return
        self._player.toggle_pause()
    RADIO_MAX_RETRIES = 3
    def _start_radio(self, station: dict):
        self._stop_recording()   # la grabación es de la emisora anterior
        self._cancel_radio_reconnect()
        self._radio_retry = 0
        self._radio_playing_since = None
        self._radio_live = True
        self._player.play(station.get('url', ''))
        self._update_play_buttons(True)
    def _stop_radio(self):
        """Detiene la emisión pero conserva emisora, carátula y título, para
        poder volver a conectar con el mismo botón."""
        self._radio_live = False
        self._stop_recording()
        self._cancel_radio_reconnect()
        self._player.stop()
        self._spectrum_viz.reset()
        self._mini_cover_halo.reset()
        self._cover_halo.reset()
        self._update_play_buttons(False)
    def _cancel_radio_reconnect(self):
        if self._radio_retry_id:
            GLib.source_remove(self._radio_retry_id)
            self._radio_retry_id = None
    def _try_radio_reconnect(self) -> bool:
        """Programa un reintento con espera creciente (2, 4, 8 s). False si
        ya se agotaron los intentos. Si la emisión llevaba un buen rato
        sonando, el corte cuenta como uno nuevo y el contador se reinicia
        (evita que una emisora que corta y acepta en bucle reintente sin fin)."""
        if not (self._is_radio and self._radio_live and self._current_station):
            return False
        if (self._radio_playing_since is not None
                and GLib.get_monotonic_time() - self._radio_playing_since > 30_000_000):
            self._radio_retry = 0
        self._radio_playing_since = None
        if self._radio_retry >= self.RADIO_MAX_RETRIES:
            self._cancel_radio_reconnect()
            return False
        self._radio_retry += 1
        delay = 2 ** self._radio_retry
        log.info('Stream cortado; reintento %d/%d en %d s',
                 self._radio_retry, self.RADIO_MAX_RETRIES, delay)
        toast = Adw.Toast(use_markup=False, title=_('Se cortó la emisión. Reconectando ({attempt}/{max_attempts})…')
                          .format(attempt=self._radio_retry,
                                  max_attempts=self.RADIO_MAX_RETRIES))
        toast.set_timeout(delay)
        self._toast_overlay.add_toast(toast)
        self._cancel_radio_reconnect()
        self._radio_retry_id = GLib.timeout_add_seconds(delay, self._radio_reconnect_now)
        return True
    def _radio_reconnect_now(self):
        self._radio_retry_id = None
        if self._is_radio and self._radio_live and self._current_station:
            self._player.play(self._current_station.get('url', ''))
        return GLib.SOURCE_REMOVE
    def _on_prev_track(self, _btn):
        if self._current_episode is not None:
            self._skip_podcast(-SKIP_BACK_S)
        else:
            self._navigate(-1)
    def _on_next_track(self, _btn):
        if self._current_episode is not None:
            self._skip_podcast(SKIP_FORWARD_S)
        else:
            self._navigate(+1)
    def _navigate(self, delta: int):
        listbox = self._radio_list if self._is_radio else self._mp3_list
        target  = self._next_visible_row(listbox, self._current_track_index, delta)
        if target is not None:
            listbox.select_row(target)
            listbox.emit('row-activated', target)
    # ── Playlist helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _row_index(listbox: Gtk.ListBox, target_row: Gtk.ListBoxRow) -> int:
        i = 0
        while True:
            row = listbox.get_row_at_index(i)
            if row is None:
                return -1
            if row is target_row:
                return i
            i += 1
    @staticmethod
    def _next_visible_row(listbox: Gtk.ListBox, current: int,
                          delta: int) -> Gtk.ListBoxRow | None:
        # Solo get_visible() (filtrado por búsqueda / cabecera de género
        # colapsada) — get_mapped() exigiría además que la página que
        # contiene la lista esté físicamente en pantalla, lo que falla en
        # el modo mini (esa página queda oculta/desmapeada) y rompía
        # anterior/siguiente ahí. Se excluyen las GenreHeaderRow: no son
        # pistas reproducibles, y _on_station_activated las ignora en
        # silencio, dejando la navegación "atascada" si se aterriza en una.
        visible = []
        i = 0
        while True:
            row = listbox.get_row_at_index(i)
            if row is None:
                break
            if row.get_visible() and not isinstance(row, GenreHeaderRow):
                visible.append((i, row))
            i += 1
        if not visible:
            return None
        pos = next((p for p, (idx, _) in enumerate(visible) if idx == current), -1)
        new_pos = pos + delta
        if new_pos < 0 or new_pos >= len(visible):
            return None
        return visible[new_pos][1]
    def _on_stop(self, _btn):
        self._radio_live = False
        self._stop_recording()
        self._cancel_radio_reconnect()
        self._player.stop()
        self._stop_position_timer()
        self._seek_bar.set_value(0)
        self._pos_label.set_text('0:00')
        self._mini_seek_bar.set_value(0)
        self._mini_pos_label.set_text('0:00')
        self._spectrum_viz.reset()
        self._mini_cover_halo.reset()
        self._cover_halo.reset()
        self._play_btn.set_icon_name('m3-play-arrow-symbolic')
        self._mini_play_btn.set_icon_name('m3-play-arrow-symbolic')
        self._current_cover_data = None
        self._refresh_cover_backgrounds()
    # ── Player signal handlers ─────────────────────────────────────────────────

    def _on_metadata(self, _player, title, artist, album):
        GLib.idle_add(lambda: (self._mpris_update(), False)[1])
        if title:
            self._title_label.set_text(title)
            self._mini_title_label.set_text(title)
            if self._is_radio:
                self._record_song(title, artist or '')
            if self._is_radio and title != self._last_notified_title:
                self._last_notified_title = title
                if self._desktop_notifications:
                    self._notify_now_playing(title, artist or '')
        if artist:
            self._artist_label.set_text(artist)
            self._mini_artist_label.set_text(artist)
        if album:  self._album_label.set_text(album)
    def _on_cover_data(self, _player, data):
        self._current_cover_data = data
        row = self._current_mp3_row
        if (row is not None and not self._is_radio and self._current_file == row.path
                and not row.tags.get('cover_data') and data):
            # Respaldo cuando mutagen no pudo leerla (o no está instalado):
            # GStreamer sí la encuentra al reproducir; se guarda en la fila y
            # en la caché para que la lista la muestre a partir de ahora.
            row.refresh({**row.tags, 'cover_data': bytes(data)})
            self._schedule_mp3_cache_save()
        pb = _pixbuf_from_bytes(data, 160)
        if pb:
            self._cover_image.set_from_pixbuf(pb)
            self._mini_cover_image.set_from_pixbuf(pb)
        self._refresh_cover_backgrounds()
        self._mpris_update()
    def _on_spectrum(self, _player, magnitudes):
        self._spectrum_viz.push(magnitudes)
        self._mini_cover_halo.push(magnitudes)
        self._cover_halo.push(magnitudes)
    def _on_eos(self, _player):
        if self._current_episode is not None:
            self._mark_current_episode_listened()
            return
        if self._is_radio:
            # La emisora cerró el stream: se reintenta y, si no vuelve,
            # queda lista para reconectar a mano.
            if not self._try_radio_reconnect():
                self._radio_live = False
                self._update_play_buttons(False)
            return
        if self._play_mode == 'shuffle':
            self._navigate_random()
        elif self._play_mode == 'repeat':
            target = self._next_visible_row(self._mp3_list, self._current_track_index, +1)
            if target is None:
                target = self._first_visible_row(self._mp3_list)
            if target is not None:
                self._mp3_list.select_row(target)
                self._mp3_list.emit('row-activated', target)
        else:
            self._navigate(+1)
    def _navigate_random(self):
        import random
        visible = []
        i = 0
        while True:
            row = self._mp3_list.get_row_at_index(i)
            if row is None:
                break
            if row.get_visible():
                visible.append((i, row))
            i += 1
        if not visible:
            return
        candidates = [(idx, row) for idx, row in visible if idx != self._current_track_index]
        if not candidates:
            candidates = visible
        _idx, row = random.choice(candidates)
        self._mp3_list.select_row(row)
        self._mp3_list.emit('row-activated', row)
    @staticmethod
    def _first_visible_row(listbox: Gtk.ListBox) -> Gtk.ListBoxRow | None:
        i = 0
        while True:
            row = listbox.get_row_at_index(i)
            if row is None:
                return None
            if row.get_visible() and not isinstance(row, GenreHeaderRow):
                return row
            i += 1
    def _on_state_changed(self, _player, playing):
        self._update_play_buttons(playing)
        self._set_inhibit(playing)
        self._mpris_update()
        if playing and self._is_radio and self._radio_playing_since is None:
            self._radio_playing_since = GLib.get_monotonic_time()
        if playing:
            if not self._is_radio:
                self._start_position_timer()
        else:
            self._stop_position_timer()
    def _on_player_error(self, _player, error_msg):
        if self._is_radio and self._radio_live:
            if self._try_radio_reconnect():
                return
            # Reintentos agotados: el botón vuelve a "Escuchar en directo"
            # para poder reconectar con un clic.
            self._radio_live = False
            self._update_play_buttons(False)
        dialog = Adw.MessageDialog(
            transient_for=self,
            heading=_('Error de reproducción'),
            body=error_msg,
        )
        dialog.add_response('ok', _('Aceptar'))
        dialog.present()
    # ── Position timer ─────────────────────────────────────────────────────────

    def _start_position_timer(self):
        self._stop_position_timer()
        self._position_timer = GLib.timeout_add(500, self._update_position)
    def _stop_position_timer(self):
        if self._position_timer:
            GLib.source_remove(self._position_timer)
            self._position_timer = None
    def _update_position(self):
        self._mpris_update()   # mpris:length se conoce cuando ya ha empezado
        pos, dur = self._player.get_position()
        if dur > 0:
            self._seek_bar.set_value(pos / dur)
            self._pos_label.set_text(fmt_time(pos))
            self._dur_label.set_text(fmt_time(dur))
            self._mini_seek_bar.set_value(pos / dur)
            self._mini_pos_label.set_text(self._pos_label.get_text())
            self._mini_dur_label.set_text(self._dur_label.get_text())
            where = _('{position} de {duration}').format(
                position=self._pos_label.get_text(), duration=self._dur_label.get_text())
            a11y_value(self._seek_bar, where)
            a11y_value(self._mini_seek_bar, where)
            if self._current_episode is not None:
                self._maybe_save_episode_progress(pos // Gst.SECOND, dur // Gst.SECOND)
        return True
