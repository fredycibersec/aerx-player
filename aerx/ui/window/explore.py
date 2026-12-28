"""Explorar: búsqueda en Radio Browser y alta manual de emisoras."""


from gi.repository import (
    Gtk, Adw, GLib,
)

from aerx.ui.rows import StationRow
from aerx.core import netsafe, radio_browser
from aerx.ui.common import a11y_label
from aerx.i18n import _


class ExploreMixin:
    def _build_explore_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_start(16); box.set_margin_end(16)
        box.set_margin_top(16);   box.set_margin_bottom(16)
        box.set_vexpand(True)

        header = Gtk.Label(label=_('Explorar nuevas emisoras'))
        header.add_css_class('title-2')
        header.set_xalign(0)
        box.append(header)

        search_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        search_bar.set_margin_top(12); search_bar.set_margin_bottom(8)

        self._explore_search = Gtk.SearchEntry()
        self._explore_search.set_placeholder_text(_('Buscar por género o etiqueta (p.ej. jazz, pop)…'))
        a11y_label(self._explore_search, _('Buscar emisoras por género o etiqueta'))
        self._explore_search.set_hexpand(True)
        self._explore_search.connect('activate', self._on_explore_search)
        search_bar.append(self._explore_search)

        search_btn = Gtk.Button(label=_('Buscar'))
        search_btn.add_css_class('suggested-action')
        search_btn.connect('clicked', self._on_explore_search)
        search_bar.append(search_btn)
        box.append(search_bar)

        self._explore_status = Adw.StatusPage()
        self._explore_status.set_icon_name('m3-explore-symbolic')
        self._explore_status.set_title(_('Explorar'))
        self._explore_status.set_description(
            _('Busca por género o etiqueta, o pulsa Buscar para ver emisoras de España.')
        )
        self._explore_status.set_vexpand(True)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)

        self._explore_list = Gtk.ListBox()
        self._explore_list.add_css_class('boxed-list')
        self._explore_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._explore_list.connect('row-activated', self._on_explore_row_activated)
        scroll.set_child(self._explore_list)

        self._explore_stack = Gtk.Stack()
        self._explore_stack.add_named(self._explore_status, 'empty')
        self._explore_stack.add_named(scroll, 'results')
        self._explore_stack.set_vexpand(True)
        box.append(self._explore_stack)

        return box
    def _on_header_search(self, entry):
        """Barra de búsqueda de la cabecera: atajo hacia Explorar, que ya
        tiene su propia lógica de búsqueda por género/etiqueta."""
        query = entry.get_text().strip()
        if not query:
            return
        self._nav_list.select_row(self._nav_rows['explore'])
        if self._explore_search is not None:
            self._explore_search.set_text(query)
            self._on_explore_search(None)
        entry.set_text('')
    def _on_explore_search(self, _widget):
        query = self._explore_search.get_text().strip()
        while child := self._explore_list.get_first_child():
            self._explore_list.remove(child)
        self._explore_status.set_description(_('Buscando…'))
        self._explore_stack.set_visible_child_name('empty')

        if query:
            radio_browser.fetch_by_tag(
                query,
                callback=lambda data, err: GLib.idle_add(self._on_explore_result, data, err),
            )
        else:
            radio_browser.fetch_stations(
                country='Spain', limit=200,
                callback=lambda data, err: GLib.idle_add(self._on_explore_result, data, err),
            )
    def _on_explore_result(self, stations, error):
        if error:
            # La descripción de Adw.StatusPage es marcado: el error trae texto del servidor.
            self._explore_status.set_description(GLib.markup_escape_text(
                _('Error al buscar: {error}').format(error=error)))
            self._explore_stack.set_visible_child_name('empty')
            return
        stations = stations or []
        if not stations:
            self._explore_status.set_description(_('Sin resultados para esa búsqueda.'))
            self._explore_stack.set_visible_child_name('empty')
            return

        for s in stations:
            if not isinstance(s, dict):
                continue
            station = netsafe.sanitize_station({
                'name':        s.get('name', ''),
                'url':         s.get('url_resolved') or s.get('url', ''),
                'favicon':     s.get('favicon', ''),
                'genre':       s.get('tags', ''),
                'bitrate':     s.get('bitrate', ''),
                'description': s.get('country', ''),
            })
            if station is None:
                continue
            url = station['url']
            already_added = url in self._station_rows
            row = StationRow(station, is_favorite=already_added, on_toggle_fav=self._on_explore_add,
                             fav_tips=(_('Añadir a tu lista de emisoras'), _('Ya está en tu lista de emisoras')))
            if already_added:
                row.set_tooltip_text(_('Ya está en tu lista de emisoras'))
            self._explore_list.append(row)

            favicon = station.get('favicon', '')
            if favicon and favicon.startswith('http'):
                radio_browser.fetch_image(
                    favicon, lambda data, err, r=row: r.set_logo_bytes(data) if data else None,
                )

        self._explore_stack.set_visible_child_name('results')
    def _on_explore_add(self, station: dict, btn: Gtk.Button):
        url = station.get('url', '')
        if url in self._station_rows:
            return
        self._add_station_row(station)
        self._fetch_station_logos([station])
        self._refresh_home_cards()
        btn.set_icon_name('m3-star-symbolic')
        btn.set_sensitive(False)
        btn.set_tooltip_text(_('Ya está en tu lista de emisoras'))
        self._toast_overlay.add_toast(Adw.Toast(use_markup=False, title=_('Añadida: {name}').format(name=station.get('name', ''))))
    def _on_explore_row_activated(self, _listbox, row):
        if not isinstance(row, StationRow):
            return
        real_row = self._station_rows.get(row.station.get('url', ''))
        if real_row:
            self._nav_list.select_row(self._nav_rows['radio'])
            self._on_station_activated(self._radio_list, real_row)
        else:
            # Preview a not-yet-added station directly.
            self._is_radio        = True
            self._current_station = row.station
            self._current_file    = None
            self._current_episode = None
            self._pending_uri     = None
            self._title_label.set_text(row.station.get('name', ''))
            self._artist_label.set_text(row.station.get('description', ''))
            self._album_label.set_text(str(row.station.get('genre', '')))
            self._set_radio_mode(True)
            self._start_radio(row.station)
    # ── Añadir emisora manualmente ────────────────────────────────────────────

    def _on_add_station(self, _btn):
        dialog = Adw.MessageDialog(transient_for=self, heading=_('Añadir emisora'))
        dialog.add_response('cancel', _('Cancelar'))
        dialog.add_response('add', _('Añadir'))
        dialog.set_response_appearance('add', Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response('add')

        form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        form.set_margin_top(8)

        name_e = Gtk.Entry()
        name_e.set_placeholder_text(_('Nombre de la emisora *'))
        a11y_label(name_e, _('Nombre de la emisora (obligatorio)'))
        form.append(name_e)

        url_e = Gtk.Entry()
        url_e.set_placeholder_text(_('URL del stream (http://…) *'))
        a11y_label(url_e, _('URL del stream (obligatoria)'))
        form.append(url_e)

        genre_e = Gtk.Entry()
        genre_e.set_placeholder_text(_('Género (ej: Pop, Rock, Jazz)'))
        a11y_label(genre_e, _('Género'))
        form.append(genre_e)

        bitrate_e = Gtk.Entry()
        bitrate_e.set_placeholder_text(_('Bitrate kbps (ej: 128)'))
        a11y_label(bitrate_e, _('Bitrate en kbps'))
        form.append(bitrate_e)

        dialog.set_extra_child(form)
        dialog.connect('response',
                       lambda d, r: self._on_add_station_response(
                           d, r, name_e, url_e, genre_e, bitrate_e))
        dialog.present()
    def _on_add_station_response(self, _dialog, response, name_e, url_e, genre_e, bitrate_e):
        if response != 'add':
            return
        name    = name_e.get_text().strip()
        url     = url_e.get_text().strip()
        genre   = genre_e.get_text().strip() or 'Sin género'
        bitrate = bitrate_e.get_text().strip()
        if not name or not url:
            self._toast_overlay.add_toast(
                Adw.Toast(use_markup=False, title=_('El nombre y la URL son obligatorios')))
            return
        station = netsafe.sanitize_station(
            {'name': name, 'url': url, 'genre': genre,
             'bitrate': bitrate, 'description': '', 'favicon': ''})
        if station is None:
            self._toast_overlay.add_toast(
                Adw.Toast(use_markup=False, title=_('La URL tiene que empezar por http:// o https://')))
            return
        if station['url'] in self._station_rows:
            self._toast_overlay.add_toast(Adw.Toast(use_markup=False, title=_('Esa emisora ya está en la lista')))
            return
        self._add_station_row(station)
        toast = Adw.Toast(use_markup=False, title=_('Emisora "{name}" añadida').format(name=name))
        toast.set_timeout(2)
        self._toast_overlay.add_toast(toast)
