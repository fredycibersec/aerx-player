"""Ecualizador de 10 bandas: botón con desplegable en la barra de controles.

Interruptor, preajustes y una barra por banda; los cambios suenan en
caliente y se guardan (eq_enabled, eq_gains) con un pequeño retardo para
no escribir la configuración en cada paso de una barra.
"""

import threading

from gi.repository import Adw, GLib, Gtk

from aerx.core import equalizer as eq
from aerx import i18n
from aerx.i18n import _
from aerx.storage import save_config


class EqualizerMixin:
    EQ_SAVE_DELAY_MS = 800

    def _init_equalizer_state(self):
        self._eq_enabled = bool(self._config.get('eq_enabled', False))
        self._eq_gains = eq.clamp_gains(self._config.get('eq_gains', eq.FLAT))
        self._eq_save_id = 0
        self._eq_syncing = False
        self._eq_scales = []
        self._apply_equalizer()

    def _build_equalizer_button(self) -> Gtk.Widget:
        self._init_equalizer_state()
        self._eq_btn = Gtk.MenuButton()
        self._eq_btn.set_icon_name('m3-equalizer-symbolic')
        self._eq_btn.add_css_class('flat')
        if not self._player.eq_available:
            # Falta el plugin (gstreamer1.0-plugins-good): no se ofrece.
            self._eq_btn.set_visible(False)
            return self._eq_btn

        pop = Gtk.Popover()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_start(12); box.set_margin_end(12)
        box.set_margin_top(10);   box.set_margin_bottom(10)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label=_('Ecualizador'), xalign=0)
        title.add_css_class('heading')
        title.set_hexpand(True)
        header.append(title)
        self._eq_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self._eq_switch.set_tooltip_text(_('Activar el ecualizador'))
        self._eq_switch.update_property([Gtk.AccessibleProperty.LABEL], [_('Activar el ecualizador')])
        self._eq_switch.connect('notify::active', self._on_eq_switch)
        header.append(self._eq_switch)
        box.append(header)

        preset_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        preset_lbl = Gtk.Label(label=_('Preajuste'), xalign=0)
        preset_lbl.add_css_class('dim-label')
        preset_lbl.set_hexpand(True)
        preset_row.append(preset_lbl)
        reset = Gtk.Button(label=_('Restablecer'))
        reset.add_css_class('flat')
        reset.set_tooltip_text(_('Poner todas las bandas a 0 dB'))
        reset.connect('clicked', lambda _b: self._set_eq_gains(eq.FLAT))
        preset_row.append(reset)
        box.append(preset_row)

        # Botones en lugar de un Gtk.DropDown: su lista es un desplegable
        # dentro de este y, al cerrarla, GTK 4 deja de cerrar el del
        # ecualizador al pulsar fuera. Los nombres guardados y comparados
        # son los españoles; solo se traduce lo que se muestra.
        self._eq_preset_names = list(eq.PRESETS) + [eq.CUSTOM]
        if hasattr(Adw, 'WrapBox'):          # libadwaita 1.7+: fluyen como texto
            # Sin ancho natural fijo pediría una sola línea con todos.
            self._eq_preset_box = Adw.WrapBox(child_spacing=4, line_spacing=4,
                                              natural_line_length=460)
        else:
            self._eq_preset_box = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                                              max_children_per_line=4,
                                              column_spacing=4, row_spacing=4)
        self._eq_preset_box.add_css_class('eq-presets')
        self._eq_preset_box.update_property([Gtk.AccessibleProperty.LABEL], [_('Preajuste del ecualizador')])
        self._eq_preset_btns = {}
        group = None
        for name in self._eq_preset_names:
            btn = Gtk.ToggleButton(label=i18n._(name))
            if group is None:
                group = btn
            else:
                btn.set_group(group)
            if name == eq.CUSTOM:
                # Solo indica que las bandas no coinciden con un preajuste.
                btn.set_can_target(False)
                btn.set_focusable(False)
            btn.connect('toggled', self._on_eq_preset, name)
            self._eq_preset_btns[name] = btn
            self._eq_preset_box.append(btn)
            if isinstance(self._eq_preset_box, Gtk.FlowBox):
                btn.get_parent().set_focusable(False)   # el foco, en el botón
        box.append(self._eq_preset_box)

        self._eq_bands_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4,
                                     homogeneous=True)
        for i, label in enumerate(eq.BAND_LABELS):
            col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.VERTICAL,
                                             eq.GAIN_MIN, eq.GAIN_MAX, 0.5)
            scale.set_inverted(True)          # arriba = realzar
            scale.set_size_request(-1, 150)
            scale.set_draw_value(True)
            scale.set_value_pos(Gtk.PositionType.TOP)
            scale.set_digits(0)
            scale.set_format_value_func(lambda _s, v: f'{v:+.0f}' if round(v) else '0')
            scale.add_mark(0, Gtk.PositionType.RIGHT, None)
            scale.add_css_class('numeric')
            hz = f'{label} Hz' if not label.endswith('k') else f'{label[:-1]} kHz'
            scale.set_tooltip_text(hz)
            scale.update_property([Gtk.AccessibleProperty.LABEL], [_('Banda de {frequency}').format(frequency=hz)])
            scale.connect('value-changed', self._on_eq_band, i)
            col.append(scale)
            freq = Gtk.Label(label=label)
            freq.add_css_class('caption')
            freq.add_css_class('dim-label')
            col.append(freq)
            self._eq_bands_box.append(col)
            self._eq_scales.append(scale)
        box.append(self._eq_bands_box)

        note = Gtk.Label(label=_('Al realzar bandas se baja un poco el volumen\n'
                                       'para que el sonido no sature.'),
                         xalign=0)
        note.add_css_class('caption')
        note.add_css_class('dim-label')
        box.append(note)

        pop.set_child(box)
        self._eq_btn.set_popover(pop)
        self._sync_eq_widgets()
        return self._eq_btn

    # ── Estado ───────────────────────────────────────────────────────────────

    def _apply_equalizer(self):
        self._player.set_equalizer(self._eq_gains if self._eq_enabled else None)

    def _sync_eq_widgets(self):
        self._eq_syncing = True
        try:
            name = eq.match_preset(self._eq_gains)
            on = self._eq_enabled and not eq.is_flat(self._eq_gains)
            tip = (_('Ecualizador: {preset}').format(preset=i18n._(name)) if self._eq_enabled
                   else _('Ecualizador (desactivado)'))
            self._eq_btn.set_tooltip_text(tip)
            self._eq_btn.update_property([Gtk.AccessibleProperty.LABEL], [tip])
            # Resaltado (como el botón de grabar) cuando de verdad cambia el sonido.
            if on:
                self._eq_btn.add_css_class('accent')
            else:
                self._eq_btn.remove_css_class('accent')
            if not self._eq_scales:
                return
            self._eq_switch.set_active(self._eq_enabled)
            self._eq_preset_btns[name].set_active(True)
            custom = self._eq_preset_btns[eq.CUSTOM]
            if isinstance(self._eq_preset_box, Gtk.FlowBox):
                custom = custom.get_parent()
            custom.set_visible(name == eq.CUSTOM)
            self._eq_preset_box.set_sensitive(self._eq_enabled)
            self._eq_bands_box.set_sensitive(self._eq_enabled)
            for scale, g in zip(self._eq_scales, self._eq_gains):
                if scale.get_value() != g:
                    scale.set_value(g)
        finally:
            self._eq_syncing = False

    def _set_eq_gains(self, gains):
        self._eq_gains = eq.clamp_gains(gains)
        self._apply_equalizer()
        self._sync_eq_widgets()
        self._schedule_eq_save()

    def _set_eq_enabled(self, enabled: bool):
        if enabled == self._eq_enabled:
            return
        self._eq_enabled = enabled
        self._apply_equalizer()
        self._sync_eq_widgets()
        self._schedule_eq_save()

    # ── Señales ──────────────────────────────────────────────────────────────

    def _on_eq_switch(self, switch, _pspec):
        if not self._eq_syncing:
            self._set_eq_enabled(switch.get_active())

    def _on_eq_preset(self, btn, name):
        if self._eq_syncing or not btn.get_active():
            return
        if name in eq.PRESETS:
            self._set_eq_gains(eq.PRESETS[name])

    def _on_eq_band(self, scale, index):
        if self._eq_syncing:
            return
        gains = list(self._eq_gains)
        gains[index] = scale.get_value()
        self._set_eq_gains(gains)

    # ── Guardado ─────────────────────────────────────────────────────────────

    def _schedule_eq_save(self):
        if self._eq_save_id:
            GLib.source_remove(self._eq_save_id)
        self._eq_save_id = GLib.timeout_add(self.EQ_SAVE_DELAY_MS, self._flush_eq_save)

    def _flush_eq_save(self):
        self._eq_save_id = 0
        self._store_eq_config()
        cfg = dict(self._config)
        threading.Thread(target=lambda: save_config(cfg), daemon=True).start()
        return GLib.SOURCE_REMOVE

    def _flush_eq_save_sync(self):
        """Al cerrar: guarda ya lo pendiente (un hilo podría no acabar)."""
        if self._eq_save_id:
            GLib.source_remove(self._eq_save_id)
            self._eq_save_id = 0
            self._store_eq_config()
            save_config(self._config)

    def _store_eq_config(self):
        self._config['eq_enabled'] = self._eq_enabled
        self._config['eq_gains'] = list(self._eq_gains)
