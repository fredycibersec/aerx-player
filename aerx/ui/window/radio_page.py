"""Lista de emisoras: carga, géneros plegables, orden, filtro y logos."""

import logging

from gi.repository import (
    Gtk, GLib,
)

from aerx.ui.common import a11y_label
from aerx.ui.rows import NO_GENRE, GenreHeaderRow, StationRow
from aerx.storage import load_stations_file
from aerx.core import netsafe, radio_browser
from aerx.i18n import _

log = logging.getLogger('aerx')


class RadioPageMixin:
    def _build_radio_page(self):
        page_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        search_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        search_bar.set_margin_start(8)
        search_bar.set_margin_end(8)
        search_bar.set_margin_top(8)
        search_bar.set_margin_bottom(4)

        self._radio_search = Gtk.SearchEntry()
        self._radio_search.set_placeholder_text(_('Buscar emisora…'))
        a11y_label(self._radio_search, _('Buscar emisora'))
        self._radio_search.set_hexpand(True)
        self._radio_search.connect('search-changed', self._filter_stations)
        search_bar.append(self._radio_search)

        add_btn = Gtk.Button()
        add_btn.set_icon_name('m3-add-symbolic')
        add_btn.set_tooltip_text(_('Añadir emisora manualmente'))
        add_btn.add_css_class('flat')
        add_btn.connect('clicked', self._on_add_station)
        search_bar.append(add_btn)

        fav_menu_btn = Gtk.MenuButton()
        fav_menu_btn.set_icon_name('m3-save-symbolic')
        fav_menu_btn.set_tooltip_text(_('Exportar / Importar favoritos'))
        fav_menu_btn.add_css_class('flat')
        fav_popover = Gtk.Popover()
        fav_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        fav_box.set_margin_start(8); fav_box.set_margin_end(8)
        fav_box.set_margin_top(8);   fav_box.set_margin_bottom(8)
        exp_btn = Gtk.Button(label=_('Exportar favoritos'))
        exp_btn.add_css_class('flat')
        exp_btn.connect('clicked', lambda b: (fav_popover.popdown(), self._on_export_favorites(b)))
        fav_box.append(exp_btn)
        imp_btn = Gtk.Button(label=_('Importar favoritos'))
        imp_btn.add_css_class('flat')
        imp_btn.connect('clicked', lambda b: (fav_popover.popdown(), self._on_import_favorites(b)))
        fav_box.append(imp_btn)
        fav_popover.set_child(fav_box)
        fav_menu_btn.set_popover(fav_popover)
        search_bar.append(fav_menu_btn)

        page_box.append(search_bar)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)

        self._radio_list = Gtk.ListBox()
        self._radio_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._radio_list.add_css_class('boxed-list')
        self._radio_list.set_margin_start(8)
        self._radio_list.set_margin_end(8)
        self._radio_list.set_margin_bottom(8)
        self._radio_list.connect('row-activated', self._on_station_activated)
        self._radio_list.set_filter_func(self._radio_filter_func)
        self._radio_list.set_sort_func(self._radio_sort_func)

        scroll.set_child(self._radio_list)
        page_box.append(scroll)

        return page_box
    # ── Sort / header for radio list ───────────────────────────────────────────

    def _radio_sort_func(self, row1, row2):
        # Favoriting a station no longer pulls it out of its genre group —
        # it always sorts by its real genre; the dedicated Favoritos page
        # (nav rail) is where "just the favorites" lives now. This avoids
        # leaving a genre header with zero stations under it once its only
        # member gets favorited.
        def _key(row):
            if isinstance(row, GenreHeaderRow):
                return (row.genre.lower(), 0, '')
            if isinstance(row, StationRow):
                genre = (row.station.get('genre', '') or NO_GENRE).lower()
                return (genre, 1, row.station.get('name', '').lower())
            return ('~', 0, '')

        k1, k2 = _key(row1), _key(row2)
        return -1 if k1 < k2 else (1 if k1 > k2 else 0)
    # ── Data loading ───────────────────────────────────────────────────────────

    def _load_builtin_stations(self):
        stations = load_stations_file()
        for s in stations:
            self._add_station_row(s)
        if stations:
            self._fetch_station_logos(stations)
        self._refresh_home_cards()
        self._refresh_favorites_page()
    def _add_station_row(self, station: dict):
        # Última barrera: ninguna emisora sin URL http(s) llega a la lista
        # (ni, por tanto, al reproductor).
        if not netsafe.is_remote_url(station.get('url')):
            log.warning('Emisora descartada por URL no válida: %r', station.get('name'))
            return
        genre = station.get('genre', '') or NO_GENRE
        if genre not in self._genre_headers:
            header = GenreHeaderRow(genre, self._toggle_genre_collapse)
            self._genre_headers[genre] = header
            self._radio_list.append(header)

        url = station.get('url', '')
        is_fav = url in self._favorites
        row = StationRow(station, is_favorite=is_fav, on_toggle_fav=self._toggle_favorite)
        self._station_rows[url] = row
        self._radio_list.append(row)
    def _fetch_station_logos(self, stations: list):
        for s in stations:
            url     = s.get('url', '')
            favicon = s.get('favicon') or s.get('favicon_url', '')
            row     = self._station_rows.get(url)
            if row and favicon and favicon.startswith('http'):
                radio_browser.fetch_image(
                    favicon,
                    lambda data, err, r=row: r.set_logo_bytes(data) if data else None,
                )
    def _toggle_genre_collapse(self, genre: str):
        if genre in self._collapsed_genres:
            self._collapsed_genres.discard(genre)
            collapsed = False
        else:
            self._collapsed_genres.add(genre)
            collapsed = True
        header = self._genre_headers.get(genre)
        if header:
            header.set_collapsed(collapsed)
        self._radio_list.invalidate_filter()
    # ── Filter functions ───────────────────────────────────────────────────────

    def _radio_filter_func(self, row):
        if isinstance(row, GenreHeaderRow):
            # Hide genre headers while searching (flat results look cleaner)
            return not bool(self._radio_search.get_text().strip())
        if not isinstance(row, StationRow):
            return True

        query = self._radio_search.get_text().lower().strip()
        if query:
            name  = row.station.get('name', '').lower()
            genre = str(row.station.get('genre', '')).lower()
            tags  = str(row.station.get('tags', '')).lower()
            desc  = str(row.station.get('description', '')).lower()
            return query in name or query in genre or query in tags or query in desc

        section = row.station.get('genre', '') or NO_GENRE
        return section not in self._collapsed_genres
    def _filter_stations(self, _widget):
        self._radio_list.invalidate_filter()
    def _on_station_logo(self, data: bytes, row: 'StationRow'):
        if data:
            row.logo_bytes = data
            row.set_logo_bytes(data)
            if self._current_station is row.station:
                GLib.idle_add(self._set_cover_from_bytes, data)
