"""Tema claro/oscuro, esquemas de color Material 3 e iconos propios."""

import threading

from gi.repository import (
    Gtk, Adw, Gdk,
)

from aerx.paths import DATA_DIR
from aerx.storage import save_config
from aerx.i18n import N_


class ThemeMixin:
    def _install_material_icons(self):
        """Registra data/icons como raíz de tema de iconos adicional, para que los
        -symbolic propios (Material Symbols descargados de fonts.google.com/icons)
        se recoloreen automáticamente igual que los iconos symbolic de sistema."""
        icon_theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        icon_theme.add_search_path(str(DATA_DIR / 'icons'))
    def _install_material_css(self):
        """Carga la línea de diseño Material Design 3: forma/tipografía/elevación
        (fija) + paleta de color (claro u oscuro, reactiva al tema del sistema)."""
        display = Gdk.Display.get_default()

        base_provider = Gtk.CssProvider()
        base_provider.load_from_path(str(DATA_DIR / 'style-m3-base.css'))
        Gtk.StyleContext.add_provider_for_display(
            display, base_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        self._m3_scheme_provider = None
        style_manager = Adw.StyleManager.get_default()
        style_manager.connect('notify::dark', lambda *_a: self._apply_m3_scheme())
        self._apply_m3_scheme()
    def _apply_m3_scheme(self):
        display = Gdk.Display.get_default()
        if self._m3_scheme_provider is not None:
            Gtk.StyleContext.remove_provider_for_display(display, self._m3_scheme_provider)

        meta = self.COLOR_SCHEMES.get(self._color_scheme, self.COLOR_SCHEMES['aerx'])
        if 'fixed' in meta:
            fname = meta['fixed']
        else:
            dark = Adw.StyleManager.get_default().get_dark()
            fname = meta['dark'] if dark else meta['light']
        provider = Gtk.CssProvider()
        provider.load_from_path(str(DATA_DIR / fname))
        Gtk.StyleContext.add_provider_for_display(
            display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1,
        )
        self._m3_scheme_provider = provider
    _THEME_SCHEME_MAP = {
        'system': Adw.ColorScheme.DEFAULT,
        'light':  Adw.ColorScheme.FORCE_LIGHT,
        'dark':   Adw.ColorScheme.FORCE_DARK,
    }
    # Esquemas de color (paletas M3 completas). 'aerx' sigue el selector
    # Tema (claro/oscuro/sistema); el resto son paletas "fijas" de temas de
    # editor/terminal conocidos, con un único look independiente del Tema.
    # Las etiquetas se traducen al mostrarlas (settings.py); los nombres
    # propios de las paletas no se traducen, por eso no llevan N_().
    COLOR_SCHEMES = {
        'aerx':                 {'label': N_('ÆRx (predeterminado)'),
                                  'light': 'style-m3-light.css', 'dark': 'style-m3-dark.css'},
        'dracula':              {'label': 'Dracula',             'fixed': 'schemes/dracula.css'},
        'tokyo-night':          {'label': 'Tokyo Night',         'fixed': 'schemes/tokyo-night.css'},
        'catppuccin-latte':     {'label': 'Catppuccin Latte',    'fixed': 'schemes/catppuccin-latte.css'},
        'catppuccin-frappe':    {'label': 'Catppuccin Frappé',   'fixed': 'schemes/catppuccin-frappe.css'},
        'catppuccin-macchiato': {'label': 'Catppuccin Macchiato', 'fixed': 'schemes/catppuccin-macchiato.css'},
        'catppuccin-mocha':     {'label': 'Catppuccin Mocha',    'fixed': 'schemes/catppuccin-mocha.css'},
        'nord':                 {'label': 'Nord',                'fixed': 'schemes/nord.css'},
        'one-dark':             {'label': 'One Dark',            'fixed': 'schemes/one-dark.css'},
        'gruvbox-dark':         {'label': 'Gruvbox Dark',        'fixed': 'schemes/gruvbox-dark.css'},
        'gruvbox-light':        {'label': 'Gruvbox Light',       'fixed': 'schemes/gruvbox-light.css'},
        'solarized-dark':       {'label': 'Solarized Dark',      'fixed': 'schemes/solarized-dark.css'},
        'solarized-light':      {'label': 'Solarized Light',     'fixed': 'schemes/solarized-light.css'},
        'monokai':              {'label': 'Monokai',             'fixed': 'schemes/monokai.css'},
        'ayu-dark':             {'label': 'Ayu Dark',            'fixed': 'schemes/ayu-dark.css'},
        'ayu-mirage':           {'label': 'Ayu Mirage',          'fixed': 'schemes/ayu-mirage.css'},
        'ayu-light':            {'label': 'Ayu Light',           'fixed': 'schemes/ayu-light.css'},
        'everforest':           {'label': 'Everforest',          'fixed': 'schemes/everforest.css'},
        'kanagawa':             {'label': 'Kanagawa',            'fixed': 'schemes/kanagawa.css'},
        'rose-pine':            {'label': 'Rosé Pine',           'fixed': 'schemes/rose-pine.css'},
        'night-owl':            {'label': 'Night Owl',           'fixed': 'schemes/night-owl.css'},
        'material-palenight':   {'label': 'Material Palenight',  'fixed': 'schemes/material-palenight.css'},
        'cyberpunk':            {'label': 'Cyberpunk',           'fixed': 'schemes/cyberpunk.css'},
    }
    def _on_theme_mode_toggled(self, btn: Gtk.ToggleButton, mode: str):
        if not btn.get_active():
            return
        self._theme_mode = mode
        self._config['theme_mode'] = mode
        threading.Thread(target=lambda: save_config(self._config), daemon=True).start()
        Adw.StyleManager.get_default().set_color_scheme(
            self._THEME_SCHEME_MAP.get(mode, Adw.ColorScheme.DEFAULT)
        )
    def _on_color_scheme_changed(self, dropdown: Gtk.DropDown, _pspec):
        idx = dropdown.get_selected()
        if idx < 0 or idx >= len(self._scheme_ids):
            return
        sid = self._scheme_ids[idx]
        if sid == self._color_scheme:
            return
        self._color_scheme = sid
        self._config['color_scheme'] = sid
        threading.Thread(target=lambda: save_config(self._config), daemon=True).start()
        self._apply_m3_scheme()
