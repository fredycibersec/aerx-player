"""Atajos de teclado y su ventana de ayuda (Ctrl+?).

Una sola tabla, SHORTCUTS, sirve para atender las teclas y para dibujar la
ventana de atajos, así que no pueden desincronizarse.

- Con Ctrl: se atienden antes que el widget con el foco (fase de captura),
  salvo mientras se escribe en un campo de texto, donde Ctrl+←/→, Ctrl+Espacio
  son de la edición; ahí solo valen los marcados con in_text.
- Sin modificadores (Espacio, flechas, M…): después del widget con el foco,
  como en la 1.1, para no quitarle la tecla a un botón, una lista o una barra.
"""

from gi.repository import Adw, Gdk, Gtk

from aerx.ui.window.speed import SKIP_BACK_S, SKIP_FORWARD_S
from aerx.i18n import _

_MODS = (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK
         | Gdk.ModifierType.SUPER_MASK | Gdk.ModifierType.SHIFT_MASK)

# (sección, [(título, aceleradores, método, in_text)])
SHORTCUTS = (
    (_('Reproducción'), (
        (_('Reproducir o pausar'), ('space', '<Control>space'), '_sc_play_pause', False),
        (_('Detener'), ('s',), '_sc_stop', False),
        (_('Anterior (en podcasts, retroceder {seconds} s)').format(seconds=SKIP_BACK_S),
         ('Left', '<Control>Left'), '_sc_prev', False),
        (_('Siguiente (en podcasts, avanzar {seconds} s)').format(seconds=SKIP_FORWARD_S),
         ('Right', '<Control>Right'), '_sc_next', False),
        (_('Subir el volumen'), ('<Control>Up',), '_sc_volume_up', True),
        (_('Bajar el volumen'), ('<Control>Down',), '_sc_volume_down', True),
        (_('Silenciar'), ('m',), '_sc_mute', False),
        (_('Velocidad del podcast: más lenta / más rápida'), ('less', 'greater'),
         '_sc_speed', False),
    )),
    (_('Radio y sonido'), (
        (_('Grabar la emisora o detener la grabación'), ('<Control>r',), '_sc_record', True),
        (_('Canciones escuchadas'), ('<Control>h',), '_sc_history', True),
        (_('Ecualizador'), ('<Control>e',), '_sc_equalizer', True),
    )),
    (_('General'), (
        (_('Buscar emisoras, géneros o podcasts'), ('<Control>f',), '_sc_search', True),
        (_('Reproductor compacto'), ('<Control>m',), '_sc_mini', True),
        (_('Ajustes'), ('<Control>comma',), '_sc_settings', True),
        (_('Atajos de teclado'), ('<Control>question', 'F1'), '_sc_help', True),
        (_('Cerrar'), ('<Control>w', '<Control>q'), '_sc_close', True),
    )),
)


def _parse(accel):
    ok, keyval, mods = Gtk.accelerator_parse(accel)
    if not ok:
        raise ValueError(f'acelerador no válido: {accel}')
    return Gdk.keyval_to_lower(keyval), mods & _MODS


def build_bindings():
    """[(keyval, mods, método, in_text)] a partir de SHORTCUTS."""
    out = []
    for _section, items in SHORTCUTS:
        for _title, accels, method, in_text in items:
            for accel in accels:
                keyval, mods = _parse(accel)
                out.append((keyval, mods, method, in_text, accel))
    return out


def match(bindings, keyval, state):
    """Atajo que corresponde a una pulsación, o None. Mayúsculas no cuentan
    salvo que el atajo las pida: «?» o «>» ya llevan Mayús según el teclado."""
    keyval = Gdk.keyval_to_lower(keyval)
    state = state & _MODS
    for b_keyval, b_mods, method, in_text, accel in bindings:
        if b_keyval != keyval:
            continue
        want = b_mods
        have = state if want & Gdk.ModifierType.SHIFT_MASK else state & ~Gdk.ModifierType.SHIFT_MASK
        if have == want:
            return method, in_text, accel
    return None


class ShortcutsMixin:
    def _install_shortcuts(self):
        self._sc_bindings = build_bindings()
        capture = Gtk.EventControllerKey()
        capture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        capture.connect('key-pressed', self._on_shortcut_key, True)
        self.add_controller(capture)
        bubble = Gtk.EventControllerKey()
        bubble.connect('key-pressed', self._on_shortcut_key, False)
        self.add_controller(bubble)

    def _focus_is_text(self) -> bool:
        w = self.get_focus()
        while w is not None:
            if isinstance(w, (Gtk.Text, Gtk.TextView, Gtk.Editable)):
                return True
            w = w.get_parent() if not isinstance(w, Gtk.Window) else None
        return False

    def _on_shortcut_key(self, _ctrl, keyval, _keycode, state, capture):
        found = match(self._sc_bindings, keyval, state)
        if found is None:
            return False
        method, in_text, accel = found
        with_mods = accel.startswith('<') or accel == 'F1'
        if with_mods != capture:
            return False          # cada atajo se atiende en su fase
        # Con un diálogo de la ventana abierto (Acerca de, atajos…) no.
        dialog = getattr(self, 'get_visible_dialog', lambda: None)()
        if dialog is not None:
            return False
        if self._focus_is_text() and not in_text:
            return False
        result = getattr(self, method)(accel)
        return result is not False

    # ── Acciones ─────────────────────────────────────────────────────────────

    def _sc_play_pause(self, _accel=None):
        self._on_play_pause(None)

    def _sc_stop(self, _accel=None):
        self._on_stop(None)

    def _sc_prev(self, _accel=None):
        self._on_prev_track(None)

    def _sc_next(self, _accel=None):
        self._on_next_track(None)

    def _sc_volume_up(self, _accel=None):
        self._vol_scale.set_value(min(1.0, self._vol_scale.get_value() + 0.05))

    def _sc_volume_down(self, _accel=None):
        self._vol_scale.set_value(max(0.0, self._vol_scale.get_value() - 0.05))

    def _sc_mute(self, _accel=None):
        self._toggle_mute()

    def _sc_speed(self, accel=None):
        if self._current_episode is None:
            return False
        self._step_podcast_rate(+1 if accel == 'greater' else -1)

    def _sc_record(self, _accel=None):
        if not self._record_btn.get_visible():
            return False
        self._record_btn.emit('clicked')

    def _sc_history(self, _accel=None):
        if not self._history_btn.get_visible() or self._mini_mode:
            return False
        self._history_btn.popup()

    def _sc_equalizer(self, _accel=None):
        if not self._eq_btn.get_visible() or self._mini_mode:
            return False
        self._eq_btn.popup()

    def _sc_search(self, _accel=None):
        if self._mini_mode or not self._header_search.get_visible():
            return False
        self._header_search.grab_focus()

    def _sc_mini(self, _accel=None):
        self._on_toggle_mini_clicked(None)

    def _sc_settings(self, _accel=None):
        if self._mini_mode:
            self._sc_mini()
        if self._focus_is_text():
            self.set_focus(None)          # el buscador se queda oculto
        row = self._nav_rows['settings']
        row.get_parent().select_row(row)

    def _sc_help(self, _accel=None):
        self._show_shortcuts()

    def _sc_close(self, _accel=None):
        self.close()

    # ── Ventana de atajos ────────────────────────────────────────────────────

    def _show_shortcuts(self):
        if hasattr(Adw, 'ShortcutsDialog'):            # libadwaita ≥ 1.8
            dialog = Adw.ShortcutsDialog()
            for section, items in SHORTCUTS:
                sec = Adw.ShortcutsSection(title=section)
                for title, accels, _m, _t in items:
                    sec.add(Adw.ShortcutsItem(title=title, accelerator=' '.join(accels)))
                dialog.add(sec)
            dialog.present(self)
            return
        # libadwaita antigua (Ubuntu 24.04): lista sencilla en un diálogo.
        grid = Gtk.Grid(row_spacing=6, column_spacing=18)
        row = 0
        for section, items in SHORTCUTS:
            head = Gtk.Label(label=section, xalign=0)
            head.add_css_class('heading')
            head.set_margin_top(6 if row else 0)
            grid.attach(head, 0, row, 2, 1)
            row += 1
            for title, accels, _m, _t in items:
                label = Gtk.Label(label=title, xalign=0, wrap=True, hexpand=True)
                grid.attach(label, 0, row, 1, 1)
                keys = Gtk.Box(spacing=6, halign=Gtk.Align.END, valign=Gtk.Align.CENTER)
                for accel in accels:
                    keys.append(Gtk.ShortcutLabel(accelerator=accel, valign=Gtk.Align.CENTER))
                grid.attach(keys, 1, row, 1, 1)
                row += 1
        grid.set_margin_start(24)
        grid.set_margin_end(24)
        grid.set_margin_top(12)
        grid.set_margin_bottom(24)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        scroll.set_child(grid)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(Adw.HeaderBar(title_widget=Adw.WindowTitle(title=_('Atajos de teclado'))))
        box.append(scroll)
        win = Adw.Window(transient_for=self, modal=True, content=box,
                         default_width=560, default_height=600)
        close = Gtk.ShortcutController()
        close.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string('Escape'),
                                        action=Gtk.NamedAction.new('window.close')))
        win.add_controller(close)
        win.present()
