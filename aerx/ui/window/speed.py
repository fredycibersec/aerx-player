"""Controles propios de los podcasts: velocidad de reproducción y saltos.

Con un episodio sonando, los botones anterior/siguiente pasan a ser
«−15 s» y «+30 s» (entre episodios no hay lista que recorrer) y aparece el
botón de velocidad, que se recuerda entre sesiones."""

import threading

from gi.repository import Gtk

from aerx.formatting import fmt_rate
from aerx.i18n import _, ngettext
from aerx.storage import save_config
from aerx.ui.common import a11y_label

PODCAST_RATES = (0.8, 1.0, 1.2, 1.5, 1.75, 2.0)
SKIP_BACK_S = 15
SKIP_FORWARD_S = 30



class PodcastSpeedMixin:

    def _build_speed_button(self) -> Gtk.Widget:
        self._speed_btn = Gtk.MenuButton()
        self._speed_btn.add_css_class('flat')
        self._speed_btn.add_css_class('numeric')
        self._speed_btn.set_tooltip_text(_('Velocidad de reproducción'))
        self._speed_btn.set_visible(False)

        pop = Gtk.Popover()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_margin_start(6); box.set_margin_end(6)
        box.set_margin_top(6);   box.set_margin_bottom(6)
        self._speed_checks = {}
        group = None
        for rate in PODCAST_RATES:
            check = Gtk.CheckButton(label=fmt_rate(rate))
            if group is None:
                group = check
            else:
                check.set_group(group)
            check.connect('toggled', self._on_speed_toggled, rate, pop)
            box.append(check)
            self._speed_checks[rate] = check
        pop.set_child(box)
        self._speed_btn.set_popover(pop)
        self._sync_speed_widgets()
        return self._speed_btn

    def _sync_speed_widgets(self):
        rate = self._podcast_rate
        self._speed_btn.set_label(fmt_rate(rate))
        self._speed_btn.update_property(
            [Gtk.AccessibleProperty.LABEL], [_('Velocidad de reproducción: {rate}').format(rate=fmt_rate(rate))])
        check = self._speed_checks.get(rate)
        if check is not None and not check.get_active():
            check.set_active(True)

    def _on_speed_toggled(self, check, rate, popover):
        if not check.get_active() or rate == self._podcast_rate:
            return
        self._set_podcast_rate(rate)
        popover.popdown()

    def _set_podcast_rate(self, rate: float):
        self._podcast_rate = rate
        self._sync_speed_widgets()
        if self._current_episode is not None:
            self._player.set_rate(rate)
            self._mpris_update()
        self._config['podcast_rate'] = rate
        threading.Thread(target=lambda: save_config(self._config), daemon=True).start()

    def _step_podcast_rate(self, delta: int):
        """Sube o baja un escalón de velocidad (para los atajos de teclado)."""
        rates = list(PODCAST_RATES)
        i = rates.index(self._podcast_rate) if self._podcast_rate in rates else rates.index(1.0)
        i = max(0, min(len(rates) - 1, i + delta))
        if rates[i] != self._podcast_rate:
            self._set_podcast_rate(rates[i])

    def _update_transport_mode(self):
        """Ajusta anterior/siguiente y el botón de velocidad según lo que
        suene: episodio de podcast o emisora/archivo."""
        podcast = self._current_episode is not None
        self._speed_btn.set_visible(podcast)
        buttons = ((self._prev_btn, self._mini_prev_btn, -SKIP_BACK_S,
                    'm3-skip-previous-symbolic', _('Anterior')),
                   (self._next_btn, self._mini_next_btn, SKIP_FORWARD_S,
                    'm3-skip-next-symbolic', _('Siguiente')))
        for main_btn, mini_btn, secs, icon, name in buttons:
            for btn in (main_btn, mini_btn):
                if podcast:
                    # Texto en vez de icono: plano, como el botón de
                    # velocidad (el estilo circular deforma el texto).
                    btn.set_label(f'{secs:+d}'.replace('-', '−'))
                    btn.remove_css_class('circular')
                    btn.add_css_class('flat')
                    btn.add_css_class('numeric')
                    tip = (ngettext('Retroceder {n} segundo', 'Retroceder {n} segundos',
                                    -secs).format(n=-secs) if secs < 0
                           else ngettext('Avanzar {n} segundo', 'Avanzar {n} segundos',
                                         secs).format(n=secs))
                else:
                    btn.set_icon_name(icon)
                    btn.remove_css_class('flat')
                    btn.remove_css_class('numeric')
                    btn.add_css_class('circular')
                    tip = name
                btn.set_tooltip_text(tip)
                a11y_label(btn, tip)

    def _skip_podcast(self, seconds: int):
        target = self._player.skip(seconds)
        if target is not None:
            self._mpris.seeked(target // 1000)
