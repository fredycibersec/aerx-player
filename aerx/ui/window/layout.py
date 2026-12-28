"""Estructura de la ventana: cabecera, barra lateral y navegación."""

import logging

from gi.repository import (
    Gtk, Adw, GObject,
)

from aerx.paths import DATA_DIR
from aerx.ui.common import a11y_label, _HAS_BREAKPOINT, _HAS_OVERLAY_SPLIT
from aerx.i18n import _

log = logging.getLogger('aerx')


class LayoutMixin:
    def _build_ui(self):
        root = Adw.ToolbarView()
        self.set_content(root)

        header = Adw.HeaderBar()
        header.add_css_class('flat')

        if _HAS_OVERLAY_SPLIT:
            self._sidebar_btn = Gtk.ToggleButton()
            self._sidebar_btn.add_css_class('flat')
            self._sidebar_btn.set_tooltip_text(_('Mostrar/ocultar panel lateral'))
            self._sidebar_btn.set_active(True)

            logo_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            logo_icon = Gtk.Image.new_from_file(str(DATA_DIR / 'icons' / 'aerx-mark.svg'))
            logo_icon.set_pixel_size(28)
            logo_box.append(logo_icon)
            logo_label = Gtk.Label(label='ÆRx')
            logo_label.add_css_class('heading')
            logo_box.append(logo_label)
            self._sidebar_btn.set_child(logo_box)

            header.pack_start(self._sidebar_btn)

        # Ajustes y Acerca de viven ahora en el rail de navegación (parte
        # baja del menú), no en la cabecera.

        self._mini_btn = Gtk.Button()
        self._mini_btn.set_icon_name('m3-picture-in-picture-symbolic')
        self._mini_btn.set_tooltip_text(_('Modo mini'))
        self._mini_btn.add_css_class('flat')
        self._mini_btn.add_css_class('circular')
        self._mini_btn.connect('clicked', self._on_toggle_mini_clicked)
        header.pack_end(self._mini_btn)

        self._header_search = Gtk.SearchEntry()
        self._header_search.set_placeholder_text(_('Buscar emisoras, géneros o podcasts…'))
        a11y_label(self._header_search, _('Buscar emisoras, géneros o podcasts'))
        self._header_search.set_hexpand(False)
        self._header_search.set_size_request(360, -1)
        self._header_search.connect('activate', self._on_header_search)
        header.set_title_widget(self._header_search)

        root.add_top_bar(header)

        nav_rail = self._build_nav_rail()

        now_playing = self._build_now_playing()
        now_playing.add_css_class('now-playing-translucent')

        self._cover_bg_picture = Gtk.Picture()
        self._cover_bg_picture.set_content_fit(Gtk.ContentFit.COVER)
        self._cover_bg_picture.set_can_shrink(True)
        self._cover_bg_picture.set_visible(False)

        self._cover_dim_layer = Gtk.Box()
        self._cover_dim_layer.add_css_class('cover-dim-layer')
        self._cover_dim_layer.set_visible(False)

        content_overlay = Gtk.Overlay()
        content_overlay.set_child(self._cover_bg_picture)
        content_overlay.add_overlay(self._cover_dim_layer)
        content_overlay.add_overlay(now_playing)

        # Content slot: swaps between the Home dashboard, the shared
        # now-playing panel (used by Radio/Local Music/Favorites) and Explore.
        # Sin transición: el contenido principal es inamovible, solo desliza
        # el panel izquierdo (ver _sidebar_stack en _build_nav_rail).
        self._content_stack = Adw.ViewStack()
        self._content_stack.add_named(self._build_home_page(), 'home')
        self._content_stack.add_named(content_overlay, 'player')
        self._content_stack.add_named(self._build_explore_page(), 'explore')
        self._content_stack.add_named(self._build_settings_page(), 'settings')

        if _HAS_OVERLAY_SPLIT:
            self._split_view = Adw.OverlaySplitView()
            self._split_view.set_sidebar(nav_rail)
            self._split_view.set_content(self._content_stack)
            self._split_view.set_sidebar_width_fraction(0.38)
            self._split_view.set_min_sidebar_width(260)
            self._split_view.set_max_sidebar_width(440)
            self._sidebar_btn.bind_property(
                'active', self._split_view, 'show-sidebar',
                GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE,
            )
            self._split_view.connect('notify::show-sidebar',
                                      lambda *_a: self._update_cover_display_mode())
            if _HAS_BREAKPOINT:
                try:
                    cond = Adw.BreakpointCondition.parse('max-width: 640sp')
                    bp   = Adw.Breakpoint.new(cond)
                    bp.add_setter(self._split_view, 'collapsed', True)
                    self.add_breakpoint(bp)
                    self._narrow_bp = bp
                except Exception:
                    log.debug('Error ignorado', exc_info=True)
            split_container = self._split_view
        else:
            paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
            paned.set_position(340)
            paned.set_shrink_start_child(False)
            paned.set_shrink_end_child(False)
            paned.set_start_child(nav_rail)
            paned.set_end_child(self._content_stack)
            split_container = paned

        controls = self._build_controls()
        bp = getattr(self, '_narrow_bp', None)
        if bp is not None:
            # En estrecho, la barra de controles se compacta para no pasar del
            # ancho que ya pide la cabecera (si no, Adw la recorta por la derecha).
            bp.add_setter(self._controls_bar, 'spacing', 2)
            bp.add_setter(self._vol_scale, 'width-request', 48)
            bp.add_setter(self._controls_bar, 'margin-start', 4)
            bp.add_setter(self._controls_bar, 'margin-end', 4)
            # Detener sobra en estrecho: en radio el botón principal ya
            # detiene la emisión y en el resto basta con pausar.
            bp.add_setter(self._stop_btn, 'visible', False)
            bp.add_setter(self._live_lbl, 'visible', False)
            # Los tiempos se ocultan (la barra sigue diciendo «pos de dur» a
            # los lectores de pantalla); con ellos la de podcast pedía 572 px.
            bp.add_setter(self._pos_label, 'visible', False)
            bp.add_setter(self._dur_label, 'visible', False)
            bp.connect('apply', lambda _b: self._controls_bar.add_css_class('controls-compact'))
            bp.connect('unapply', lambda _b: self._controls_bar.remove_css_class('controls-compact'))
            # La cabecera pedía ~620 px por el buscador de 360: en estrecho
            # se acorta para que quepa en el mínimo de la ventana.
            bp.add_setter(self._header_search, 'width-request', 150)
            bp.add_setter(self._header_search, 'placeholder-text', _('Buscar…'))

        content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        content_box.append(split_container)
        content_box.append(controls)

        self._mode_stack = Gtk.Stack()
        self._mode_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._mode_stack.set_transition_duration(150)
        # Homogéneo por defecto = el Stack pide el tamaño máximo de TODAS sus
        # páginas (también la oculta), lo que impide encoger la ventana al
        # tamaño mini: que solo pida el tamaño de la página visible.
        self._mode_stack.set_hhomogeneous(False)
        self._mode_stack.set_vhomogeneous(False)
        self._mode_stack.add_named(content_box, 'normal')
        self._mode_stack.add_named(self._build_mini_player(), 'mini')

        self._toast_overlay = Adw.ToastOverlay()
        self._toast_overlay.set_child(self._mode_stack)
        root.set_content(self._toast_overlay)

        self._nav_list.select_row(self._nav_rows['home'])

        self._install_shortcuts()
    _NAV_LABELS = {
        'radio': _('Radio'), 'local': _('Música local'), 'favorites': _('Favoritos'),
        'podcasts': _('Podcasts'),
    }
    def _build_nav_rail(self) -> Gtk.Widget:
        """Left column, drill-down style: shows either the section MENU
        (logo + 5 nav rows) or, for sections with a list (Radio/Local
        Music/Favorites), that section's LIST with a back arrow to return
        to the menu — never both at once. Home/Explore have no list of
        their own, so selecting them always keeps the menu visible."""
        self._sidebar_stack = Gtk.Stack()
        self._sidebar_stack.set_vexpand(True)
        # Único punto que desliza: menú (Inicio/Explorar/Ajustes) <-> lista
        # de una sección (Radio/Local/Favoritos/Podcasts). El contenido
        # principal a la derecha es inamovible.
        self._sidebar_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self._sidebar_stack.set_transition_duration(220)

        # ── "menu" page: section navigation (logo now lives in the
        # headerbar, replacing the old plain toggle icon) ──
        menu_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        menu_box.set_margin_top(8)

        self._nav_list = Gtk.ListBox()
        self._nav_list.add_css_class('navigation-sidebar')
        self._nav_list.set_selection_mode(Gtk.SelectionMode.SINGLE)

        for nav_id, icon_name, label_text in (
            ('home',      'm3-home-symbolic',          _('Inicio')),
            ('radio',     'm3-radio-symbolic',         _('Radio')),
            ('local',     'm3-library-music-symbolic', _('Música local')),
            ('favorites', 'm3-star-symbolic',           _('Favoritos')),
            ('podcasts',  'm3-podcasts-symbolic',       _('Podcasts')),
            ('explore',   'm3-explore-symbolic',        _('Explorar')),
        ):
            row = Gtk.ListBoxRow()
            row.nav_id = nav_id
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row_box.set_margin_start(12); row_box.set_margin_end(12)
            row_box.set_margin_top(9);    row_box.set_margin_bottom(9)
            row_box.append(Gtk.Image.new_from_icon_name(icon_name))
            label = Gtk.Label(label=label_text)
            label.set_xalign(0)
            row_box.append(label)
            row.set_child(row_box)
            a11y_label(row, label_text)
            self._nav_list.append(row)
            self._nav_rows[nav_id] = row

        # 'row-selected' covers programmatic self._nav_list.select_row(...)
        # (Home cards, Explore add, etc.); 'row-activated' additionally
        # covers the user re-clicking the row that's already selected —
        # select_row() alone wouldn't re-emit 'row-selected' for that case,
        # which would leave the rail stuck on the list page with no way
        # back in short of the back arrow.
        self._nav_list.connect('row-selected', self._on_nav_selected)
        self._nav_list.connect('row-activated', self._on_nav_selected)
        menu_box.append(self._nav_list)

        # Spacer pushes Ajustes/Acerca de to the bottom of the menu.
        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        menu_box.append(spacer)

        self._nav_list_bottom = Gtk.ListBox()
        self._nav_list_bottom.add_css_class('navigation-sidebar')
        self._nav_list_bottom.set_selection_mode(Gtk.SelectionMode.SINGLE)

        for nav_id, icon_name, label_text, selectable in (
            ('settings', 'm3-settings-symbolic', _('Ajustes'), True),
            # "Acerca de" abre un modal — no es un destino de navegación,
            # así que no debe quedar marcado como sección activa.
            ('about',    'm3-info-symbolic',     _('Acerca de'), False),
        ):
            row = Gtk.ListBoxRow()
            row.nav_id = nav_id
            row.set_selectable(selectable)
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row_box.set_margin_start(12); row_box.set_margin_end(12)
            row_box.set_margin_top(9);    row_box.set_margin_bottom(9)
            row_box.append(Gtk.Image.new_from_icon_name(icon_name))
            label = Gtk.Label(label=label_text)
            label.set_xalign(0)
            row_box.append(label)
            row.set_child(row_box)
            a11y_label(row, label_text)
            self._nav_list_bottom.append(row)
            self._nav_rows[nav_id] = row

        self._nav_list_bottom.connect('row-selected', self._on_nav_selected)
        self._nav_list_bottom.connect('row-activated', self._on_nav_selected)
        menu_box.append(self._nav_list_bottom)

        # ── "list" page: back arrow + section title + that section's list ──
        list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        back_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        back_row.set_margin_start(4); back_row.set_margin_end(12)
        back_row.set_margin_top(8);   back_row.set_margin_bottom(8)
        back_btn = Gtk.Button()
        back_btn.set_icon_name('m3-arrow-back-symbolic')
        back_btn.set_tooltip_text(_('Volver al menú'))
        back_btn.add_css_class('flat')
        back_btn.add_css_class('circular')
        back_btn.connect('clicked', self._on_nav_back)
        back_row.append(back_btn)
        self._section_title_label = Gtk.Label()
        self._section_title_label.add_css_class('title-2')
        self._section_title_label.set_xalign(0)
        back_row.append(self._section_title_label)
        list_box.append(back_row)
        list_box.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        self._section_stack = Adw.ViewStack()
        self._section_stack.set_vexpand(True)
        self._section_stack.add_named(self._build_radio_page(), 'radio')
        self._section_stack.add_named(self._build_mp3_page(), 'local')
        self._section_stack.add_named(self._build_favorites_page(), 'favorites')
        self._section_stack.add_named(self._build_podcasts_page(), 'podcasts')
        list_box.append(self._section_stack)

        self._sidebar_stack.add_named(menu_box, 'menu')
        self._sidebar_stack.add_named(list_box, 'list')
        return self._sidebar_stack
    def _on_nav_back(self, _btn):
        self._sidebar_stack.set_visible_child_name('menu')
    def _on_nav_selected(self, listbox, row):
        if row is None:
            return
        nav_id = row.nav_id

        if nav_id == 'about':
            self._on_about(None)
            return

        # The two nav lists (main + bottom) each keep their own selection
        # state — clear the other one so only one pill is ever lit.
        other = self._nav_list_bottom if listbox is self._nav_list else self._nav_list
        other.unselect_all()

        content_page = {
            'home': 'home', 'radio': 'player', 'local': 'player',
            'favorites': 'player', 'podcasts': 'player',
            'explore': 'explore', 'settings': 'settings',
        }[nav_id]
        self._content_stack.set_visible_child_name(content_page)

        has_list = nav_id in self._NAV_LABELS
        if has_list:
            self._section_stack.set_visible_child_name(nav_id)
            self._section_title_label.set_label(self._NAV_LABELS[nav_id])
            self._sidebar_stack.set_visible_child_name('list')
        else:
            self._sidebar_stack.set_visible_child_name('menu')

        if self._mode_btn is not None:
            self._mode_btn.set_visible(nav_id == 'local')
