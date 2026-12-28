"""Favoritos: lista, marcar/desmarcar e importar/exportar."""

import json
import os
import threading

from gi.repository import (
    Gtk, Adw, Gio,
)

from aerx.ui.rows import FAV_TIPS, StationRow
from aerx.core import netsafe, radio_browser
from aerx.storage import save_config
from aerx.i18n import _, ngettext
from aerx.ui.common import a11y_label


class FavoritesMixin:
    def _build_favorites_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        search_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        search_bar.set_margin_start(8); search_bar.set_margin_end(8)
        search_bar.set_margin_top(8);   search_bar.set_margin_bottom(4)

        self._favorites_search = Gtk.SearchEntry()
        self._favorites_search.set_placeholder_text(_('Buscar en favoritos…'))
        a11y_label(self._favorites_search, _('Buscar en favoritos'))
        self._favorites_search.set_hexpand(True)
        self._favorites_search.connect(
            'search-changed', lambda _w: self._favorites_list.invalidate_filter()
        )
        search_bar.append(self._favorites_search)
        box.append(search_bar)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)

        self._favorites_list = Gtk.ListBox()
        self._favorites_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._favorites_list.add_css_class('boxed-list')
        self._favorites_list.set_margin_start(8)
        self._favorites_list.set_margin_end(8)
        self._favorites_list.set_margin_bottom(8)
        self._favorites_list.connect('row-activated', self._on_favorites_row_activated)
        self._favorites_list.set_filter_func(self._favorites_filter_func)
        scroll.set_child(self._favorites_list)
        box.append(scroll)

        return box
    def _favorites_filter_func(self, row):
        query = self._favorites_search.get_text().lower().strip()
        if not query:
            return True
        name  = row.station.get('name', '').lower()
        genre = str(row.station.get('genre', '')).lower()
        return query in name or query in genre
    def _on_favorites_row_activated(self, _listbox, row):
        if not isinstance(row, StationRow):
            return
        real_row = self._station_rows.get(row.station.get('url', ''))
        if real_row:
            self._on_station_activated(self._radio_list, real_row)
    def _refresh_favorites_page(self):
        if self._favorites_list is None:
            return
        while child := self._favorites_list.get_first_child():
            self._favorites_list.remove(child)
        for url in self._favorites:
            src = self._station_rows.get(url)
            if not src:
                continue
            row = StationRow(src.station, is_favorite=True, on_toggle_fav=self._toggle_favorite)
            if src.logo_bytes:
                row.set_logo_bytes(src.logo_bytes)
            else:
                favicon = src.station.get('favicon') or src.station.get('favicon_url', '')
                if favicon and favicon.startswith('http'):
                    radio_browser.fetch_image(
                        favicon,
                        lambda data, err, r=row: r.set_logo_bytes(data) if data else None,
                    )
            self._favorites_list.append(row)
    def _on_favorites_changed(self):
        """Call after self._favorites is mutated, from wherever a star was
        toggled (main list, Explore, Home cards), to keep Home and the
        Favorites page in sync."""
        self._refresh_home_cards()
        self._refresh_favorites_page()
    # ── Favorites & collapse ───────────────────────────────────────────────────

    def _toggle_favorite(self, station: dict, btn: Gtk.Button):
        url = station.get('url', '')
        if url in self._favorites:
            self._favorites.discard(url)
            btn.set_icon_name('m3-star-outline-symbolic')
            btn.set_tooltip_text(FAV_TIPS[0])
        else:
            self._favorites.add(url)
            btn.set_icon_name('m3-star-symbolic')
            btn.set_tooltip_text(FAV_TIPS[1])
        self._config['favorites'] = list(self._favorites)
        threading.Thread(target=lambda: save_config(self._config), daemon=True).start()
        self._radio_list.invalidate_sort()
        self._radio_list.invalidate_filter()
        self._on_favorites_changed()
    # ── Exportar / Importar favoritos ─────────────────────────────────────────

    def _on_export_favorites(self, _btn):
        if not self._favorites:
            self._toast_overlay.add_toast(
                Adw.Toast(use_markup=False, title=_('No hay favoritos para exportar')))
            return
        dialog = Gtk.FileDialog()
        dialog.set_title(_('Exportar favoritos'))
        dialog.set_initial_name('favoritos_aerx.json')
        dialog.save(self, None, self._on_export_finish)
    def _on_export_finish(self, dialog, result):
        try:
            gfile = dialog.save_finish(result)
        except Exception:
            return
        if not gfile:
            return
        stations = [self._station_rows[u].station
                    for u in self._favorites if u in self._station_rows]
        try:
            with open(gfile.get_path(), 'w', encoding='utf-8') as f:
                json.dump(stations, f, indent=2, ensure_ascii=False)
            n = len(stations)
            toast = Adw.Toast(use_markup=False, title=ngettext('{n} favorito exportado', '{n} favoritos exportados',
                                             n).format(n=n))
            self._toast_overlay.add_toast(toast)
        except Exception as e:
            self._toast_overlay.add_toast(Adw.Toast(use_markup=False,
                title=_('Error al exportar: {error}').format(error=e)))
    def _on_import_favorites(self, _btn):
        dialog = Gtk.FileDialog()
        dialog.set_title(_('Importar favoritos'))
        ff = Gtk.FileFilter()
        ff.set_name('JSON')
        ff.add_pattern('*.json')
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(ff)
        dialog.set_filters(filters)
        dialog.open(self, None, self._on_import_finish)
    def _on_import_finish(self, dialog, result):
        try:
            gfile = dialog.open_finish(result)
        except Exception:
            return
        if not gfile:
            return
        try:
            path = gfile.get_path()
            if os.path.getsize(path) > netsafe.MAX_IMPORT_BYTES:
                raise ValueError(_('el fichero es demasiado grande'))
            with open(path, encoding='utf-8') as f:
                stations = netsafe.sanitize_station_list(json.load(f))
        except Exception as e:
            self._toast_overlay.add_toast(Adw.Toast(use_markup=False,
                title=_('Error al importar: {error}').format(error=e)))
            return
        added = 0
        for s in stations:
            url = s['url']
            if url not in self._station_rows:
                self._add_station_row(s)
            self._favorites.add(url)
            row = self._station_rows.get(url)
            if row:
                row.set_favorite(True)
            added += 1
        if added:
            self._config['favorites'] = list(self._favorites)
            threading.Thread(target=lambda: save_config(self._config), daemon=True).start()
            self._radio_list.invalidate_sort()
            self._radio_list.invalidate_filter()
        self._toast_overlay.add_toast(Adw.Toast(use_markup=False,
            title=ngettext('{n} favorito importado', '{n} favoritos importados',
                           added).format(n=added)))
