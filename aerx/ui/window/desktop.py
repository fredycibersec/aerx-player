"""Integración con el escritorio: suspensión, MPRIS y notificaciones."""

import logging
import hashlib
from pathlib import Path

from gi.repository import (
    Gtk, GLib, Gio,
)

from aerx.core import netsafe
from aerx.i18n import _

log = logging.getLogger('aerx')


class DesktopMixin:
    # ── Integración con el escritorio: suspensión y MPRIS ───────────────────

    def _set_inhibit(self, playing: bool):
        """Evita que el equipo se suspenda mientras suena algo."""
        app = self.get_application()
        if not app:
            return
        if playing and not self._inhibit_cookie:
            self._inhibit_cookie = app.inhibit(
                self, Gtk.ApplicationInhibitFlags.SUSPEND, _('Reproduciendo audio'))
        elif not playing and self._inhibit_cookie:
            app.uninhibit(self._inhibit_cookie)
            self._inhibit_cookie = 0
    def _mpris_update(self):
        if getattr(self, '_mpris', None):
            self._mpris.update()
    def _mpris_art_url(self) -> str:
        """Escribe la carátula actual en la caché y devuelve su file://, que
        es lo que MPRIS espera en mpris:artUrl. Solo reescribe si cambia."""
        data = self._current_cover_data
        if not data or not netsafe.is_safe_image(data):
            return ''
        digest = hashlib.sha1(data).hexdigest()
        if self._mpris_art[0] == digest:
            return self._mpris_art[1]
        art_dir = Path(GLib.get_user_cache_dir()) / 'aerx-player' / 'mpris'
        try:
            art_dir.mkdir(parents=True, exist_ok=True)
            for old in art_dir.iterdir():
                old.unlink(missing_ok=True)
            path = art_dir / f'{digest}.{netsafe.image_kind(data)}'
            path.write_bytes(data)
            url = path.as_uri()
        except OSError:
            log.debug('No se pudo escribir la carátula para MPRIS', exc_info=True)
            url = ''
        self._mpris_art = (digest, url)
        return url
    def mpris_state(self) -> dict:
        has_track = bool(self._current_station or self._current_file or self._current_episode)
        playing = self._player.is_playing
        if playing:
            status = 'Playing'
        elif has_track and not self._is_radio and self._player.has_media:
            status = 'Paused'
        else:
            status = 'Stopped'
        length_us = 0
        if has_track and not self._is_radio:
            _pos, dur = self._player.get_position()
            length_us = max(0, dur // 1000)
        return {
            'has_track': has_track,
            'status':    status,
            'title':     self._title_label.get_text() if has_track else '',
            'artist':    self._artist_label.get_text() if has_track else '',
            'album':     self._album_label.get_text() if has_track else '',
            'length_us': length_us,
            'art_url':   self._mpris_art_url() if has_track else '',
            'volume':    self._vol_scale.get_value(),
            'loop':      'Playlist' if self._play_mode == 'repeat' else 'None',
            'shuffle':   self._play_mode == 'shuffle',
            'can_next':  has_track and self._current_episode is None,
            'can_prev':  has_track and self._current_episode is None,
            'can_play':  has_track,
            'can_pause': has_track and not self._is_radio,
            'can_seek':  has_track and not self._is_radio and length_us > 0,
            'rate':      self._player.get_rate() if self._current_episode is not None else 1.0,
        }
    def mpris_position_us(self) -> int:
        if self._is_radio:
            return 0
        pos, _dur = self._player.get_position()
        return max(0, pos // 1000)
    def mpris_action(self, action: str, *args):
        if action == 'playpause':
            self._on_play_pause(None)
        elif action == 'play':
            if not self._player.is_playing:
                self._on_play_pause(None)
        elif action == 'pause':
            if self._is_radio:
                if self._radio_live:
                    self._stop_radio()
            elif self._player.is_playing:
                self._player.toggle_pause()
        elif action == 'stop':
            self._on_stop(None)
        elif action == 'next':
            self._navigate(+1)
        elif action == 'previous':
            self._navigate(-1)
        elif action in ('seek', 'set_position') and not self._is_radio:
            pos, dur = self._player.get_position()
            target_ns = (pos + args[0] * 1000) if action == 'seek' else args[0] * 1000
            if dur > 0:
                target_ns = max(0, min(dur, target_ns))
                self._player.seek(int(target_ns))
                self._mpris.seeked(int(target_ns) // 1000)
        elif action == 'volume':
            self._vol_scale.set_value(args[0])
        elif action == 'raise':
            self.present()
        elif action == 'quit':
            self.close()
    # ── Notificaciones de escritorio ──────────────────────────────────────────

    def _notify_now_playing(self, title: str, body: str = ''):
        try:
            notif = Gio.Notification.new(title or 'ÆRx Player')
            if body:
                notif.set_body(body)
            self.get_application().send_notification('aerx-now-playing', notif)
        except Exception:
            log.debug('Error ignorado', exc_info=True)
