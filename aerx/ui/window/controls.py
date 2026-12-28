"""Barra de controles: transporte, posición, volumen, teclado y temporizador."""

import threading

from gi.repository import (
    Gtk, Adw, GLib,
)

from aerx.storage import save_config
from aerx.ui.common import a11y_label, a11y_value
from aerx.i18n import _, ngettext


class ControlsMixin:
    def _build_controls(self) -> Gtk.Widget:
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._controls_bar = bar
        bar.add_css_class('toolbar')
        bar.set_margin_start(16); bar.set_margin_end(16)
        bar.set_margin_top(8);    bar.set_margin_bottom(8)

        self._prev_btn = Gtk.Button()
        self._prev_btn.set_icon_name('m3-skip-previous-symbolic')
        self._prev_btn.add_css_class('circular')
        self._prev_btn.set_tooltip_text(_('Anterior'))
        self._prev_btn.connect('clicked', self._on_prev_track)
        bar.append(self._prev_btn)

        self._play_btn = Gtk.Button()
        self._play_btn.set_icon_name('m3-play-arrow-symbolic')
        self._play_btn.add_css_class('circular')
        self._play_btn.add_css_class('suggested-action')
        self._play_btn.add_css_class('m3-fab')
        self._play_btn.set_size_request(56, 56)
        self._play_btn.set_tooltip_text(_('Reproducir'))
        self._play_btn.connect('clicked', self._on_play_pause)
        bar.append(self._play_btn)

        stop_btn = Gtk.Button()
        stop_btn.set_icon_name('m3-stop-symbolic')
        stop_btn.add_css_class('circular')
        stop_btn.set_tooltip_text(_('Detener'))
        stop_btn.connect('clicked', self._on_stop)
        bar.append(stop_btn)
        self._stop_btn = stop_btn

        self._next_btn = Gtk.Button()
        self._next_btn.set_icon_name('m3-skip-next-symbolic')
        self._next_btn.add_css_class('circular')
        self._next_btn.set_tooltip_text(_('Siguiente'))
        self._next_btn.connect('clicked', self._on_next_track)
        bar.append(self._next_btn)

        self._mode_btn = Gtk.Button()
        _mode_icon, _mode_label = next(
            ((icon, label) for name, icon, label in self._PLAY_MODES if name == self._play_mode),
            ('m3-playlist-play-symbolic', _('Modo: Secuencial')))
        self._mode_btn.set_icon_name(_mode_icon)
        self._mode_btn.set_tooltip_text(_mode_label)
        self._mode_btn.add_css_class('flat')
        self._mode_btn.set_visible(False)
        self._mode_btn.connect('clicked', self._on_toggle_play_mode)
        bar.append(self._mode_btn)
        bar.append(self._build_speed_button())

        self._progress_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self._progress_box.set_hexpand(True)

        self._pos_label = Gtk.Label(label='0:00')
        self._pos_label.add_css_class('caption')
        self._pos_label.add_css_class('numeric')
        self._progress_box.append(self._pos_label)

        self._seek_bar = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 0.01)
        self._seek_bar.set_hexpand(True)
        self._seek_bar.set_draw_value(False)
        self._seek_bar.add_css_class('m3-wavy')
        a11y_label(self._seek_bar, _('Posición de reproducción'))
        self._seek_bar.connect('change-value', self._on_seek)
        self._progress_box.append(self._seek_bar)

        self._dur_label = Gtk.Label(label='0:00')
        self._dur_label.add_css_class('caption')
        self._dur_label.add_css_class('numeric')
        self._progress_box.append(self._dur_label)

        bar.append(self._progress_box)

        self._live_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self._live_box.set_hexpand(True)
        self._live_box.set_halign(Gtk.Align.CENTER)
        live_dot = Gtk.Label(label='●')
        live_dot.add_css_class('error')
        self._live_box.append(live_dot)
        live_lbl = Gtk.Label(label=_('EN DIRECTO'))
        live_lbl.add_css_class('caption')
        self._live_box.append(live_lbl)
        self._live_lbl = live_lbl
        a11y_label(live_dot, _('En directo'))
        bar.append(self._live_box)
        self._live_box.set_visible(False)
        bar.append(self._build_history_button())
        bar.append(self._build_record_button())

        bar.append(self._build_equalizer_button())

        self._vol_btn = Gtk.Button()
        self._vol_btn.set_icon_name('m3-volume-up-symbolic')
        self._vol_btn.add_css_class('flat')
        self._vol_btn.add_css_class('circular')
        self._vol_btn.set_tooltip_text(_('Silenciar'))
        self._vol_btn.connect('clicked', self._on_vol_btn_clicked)
        bar.append(self._vol_btn)

        self._vol_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 0.05)
        self._vol_scale.set_value(self._player.get_volume())
        self._vol_scale.set_size_request(100, -1)
        self._vol_scale.set_draw_value(False)
        # Pista recta y fina M3 (no "wavy" como la barra de progreso).
        self._vol_scale.add_css_class('m3-linear')
        a11y_label(self._vol_scale, _('Volumen'))
        a11y_value(self._vol_scale, _('{percent} %').format(percent=round(self._vol_scale.get_value() * 100)))
        self._vol_scale.connect('value-changed', self._on_volume_changed)
        bar.append(self._vol_scale)

        self._sleep_btn = Gtk.MenuButton()
        self._sleep_btn.set_icon_name('m3-alarm-symbolic')
        self._sleep_btn.set_tooltip_text(_('Temporizador de apagado'))
        self._sleep_btn.add_css_class('flat')
        sleep_pop = Gtk.Popover()
        sleep_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        sleep_box.set_margin_start(8); sleep_box.set_margin_end(8)
        sleep_box.set_margin_top(8);   sleep_box.set_margin_bottom(8)
        for mins, lbl in [(0, _('Desactivar')), (15, _('15 minutos')),
                          (30, _('30 minutos')), (60, _('1 hora')), (90, _('90 minutos'))]:
            sb = Gtk.Button(label=lbl)
            sb.add_css_class('flat')
            sb.connect('clicked', lambda b, m=mins: (sleep_pop.popdown(),
                                                      self._on_sleep_timer_set(m)))
            sleep_box.append(sb)
        sleep_pop.set_child(sleep_box)
        self._sleep_btn.set_popover(sleep_pop)
        bar.append(self._sleep_btn)

        separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        wrapper = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        wrapper.append(separator)
        wrapper.append(bar)
        return wrapper
    def _update_play_buttons(self, playing: bool):
        if self._is_radio:
            icon = 'm3-stop-symbolic' if self._radio_live else 'm3-play-arrow-symbolic'
            tip  = _('Detener la emisión') if self._radio_live else _('Escuchar en directo')
        else:
            icon = 'm3-pause-symbolic' if playing else 'm3-play-arrow-symbolic'
            tip  = _('Pausar') if playing else _('Reproducir')
        for btn in (self._play_btn, self._mini_play_btn):
            btn.set_icon_name(icon)
            btn.set_tooltip_text(tip)
    def _on_volume_changed(self, scale):
        value = scale.get_value()
        a11y_value(scale, _('{percent} %').format(percent=round(value * 100)))
        self._player.set_volume(value)
        self._mpris_update()

        # Mantiene el icono de mute en sync también cuando el volumen se
        # arrastra a mano (no solo al pulsar el botón/atajo M).
        if value > 0.0001:
            self._last_nonzero_vol = value
            if self._muted:
                self._muted = False
                self._update_vol_icon()
        elif not self._muted:
            self._muted = True
            self._update_vol_icon()

        if self._volume_save_timer:
            GLib.source_remove(self._volume_save_timer)
        self._volume_save_timer = GLib.timeout_add(500, self._save_volume_now, value)
    def _save_volume_now(self, value):
        self._volume_save_timer = None
        self._config['volume'] = value
        threading.Thread(target=lambda: save_config(self._config), daemon=True).start()
        return GLib.SOURCE_REMOVE
    def _on_seek(self, _scale, _scroll, value):
        _pos, dur = self._player.get_position()
        if dur > 0:
            self._player.seek(int(value * dur))
            self._mpris.seeked(int(value * dur) // 1000)
        return False
# ── Keyboard shortcuts ─────────────────────────────────────────────────────────

    def _on_vol_btn_clicked(self, _btn):
        self._toggle_mute()
    def _toggle_mute(self):
        if self._muted:
            target = self._last_nonzero_vol if self._last_nonzero_vol > 0.0001 else 0.5
            self._muted = False
            self._player.set_volume(target)
            self._vol_scale.set_value(target)
        else:
            self._muted = True
            self._player.set_volume(0.0)
            self._vol_scale.set_value(0.0)
        self._update_vol_icon()
    def _update_vol_icon(self):
        if self._vol_btn is None:
            return
        self._vol_btn.set_icon_name(
            'm3-volume-off-symbolic' if self._muted else 'm3-volume-up-symbolic')
        self._vol_btn.set_tooltip_text(_('Activar sonido') if self._muted else _('Silenciar'))
    # ── Sleep timer ───────────────────────────────────────────────────────────

    def _on_sleep_timer_set(self, minutes: int):
        if self._sleep_timer_id:
            GLib.source_remove(self._sleep_timer_id)
            self._sleep_timer_id = None
        self._sleep_remaining = 0
        if minutes == 0:
            self._sleep_btn.set_tooltip_text(_('Temporizador de apagado'))
            toast = Adw.Toast(use_markup=False, title=_('Temporizador de apagado desactivado'))
            toast.set_timeout(2)
            self._toast_overlay.add_toast(toast)
            return
        self._sleep_remaining = minutes
        self._sleep_btn.set_tooltip_text(ngettext(
            'Temporizador de apagado: queda {minutes} min',
            'Temporizador de apagado: quedan {minutes} min', minutes).format(minutes=minutes))
        self._sleep_timer_id = GLib.timeout_add_seconds(60, self._tick_sleep_timer)
        toast = Adw.Toast(use_markup=False, title=ngettext(
            'La reproducción se detendrá en {minutes} minuto',
            'La reproducción se detendrá en {minutes} minutos', minutes).format(minutes=minutes))
        toast.set_timeout(2)
        self._toast_overlay.add_toast(toast)
    def _tick_sleep_timer(self):
        self._sleep_remaining -= 1
        if self._sleep_remaining <= 0:
            self._sleep_timer_id = None
            self._sleep_btn.set_tooltip_text(_('Temporizador de apagado'))
            self._on_stop(None)
            self._toast_overlay.add_toast(
                Adw.Toast(use_markup=False, title=_('Temporizador de apagado: reproducción detenida')))
            return GLib.SOURCE_REMOVE
        remaining = self._sleep_remaining
        self._sleep_btn.set_tooltip_text(ngettext(
            'Temporizador de apagado: queda {minutes} min',
            'Temporizador de apagado: quedan {minutes} min', remaining).format(minutes=remaining))
        return GLib.SOURCE_CONTINUE
