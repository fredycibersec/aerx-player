"""Filas de las listas: emisora, episodio, cabecera de género y archivo local."""

from pathlib import Path

from gi.repository import (
    Gtk, GLib, Pango,
)

from aerx.ui.common import _pixbuf_from_bytes
from aerx.formatting import fmt_duration_short, fmt_pub_date
from aerx.i18n import _


# ── Station row widget ─────────────────────────────────────────────────────────

# Género de las emisoras que no traen ninguno: se guarda así (en español)
# y se traduce solo al mostrarlo.
NO_GENRE = 'Sin género'

FAV_TIPS = (_('Añadir a favoritos'), _('Quitar de favoritos'))


class StationRow(Gtk.ListBoxRow):
    def __init__(self, station: dict, is_favorite: bool = False, on_toggle_fav=None,
                 fav_tips=FAV_TIPS):
        super().__init__()
        self.station    = station
        self._fav_tips  = fav_tips
        self.logo_bytes = None
        self.set_margin_top(2)
        self.set_margin_bottom(2)

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.set_margin_start(8)
        box.set_margin_end(8)
        box.set_margin_top(6)
        box.set_margin_bottom(6)
        self.set_child(box)

        self._logo = Gtk.Image()
        self._logo.set_pixel_size(40)
        self._logo.set_size_request(40, 40)
        self._logo.set_from_icon_name('m3-music-note-symbolic')
        box.append(self._logo)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_hexpand(True)
        vbox.set_overflow(Gtk.Overflow.HIDDEN)
        box.append(vbox)

        self._name_label = Gtk.Label(label=station.get('name', ''))
        self._name_label.set_xalign(0)
        self._name_label.add_css_class('body')
        self._name_label.set_ellipsize(Pango.EllipsizeMode.END)
        self._name_label.set_max_width_chars(28)
        vbox.append(self._name_label)

        sub = station.get('description', '') or station.get('tags', '')
        if isinstance(sub, list):
            sub = ', '.join(sub[:3])
        self._sub_label = Gtk.Label(label=str(sub)[:80])
        spoken = [station.get('name', ''), str(sub)[:80]]
        if station.get('bitrate'):
            spoken.append(f"{station.get('bitrate')} kbps")
        self.update_property([Gtk.AccessibleProperty.LABEL],
                             [', '.join(t for t in spoken if t)])
        self._sub_label.set_xalign(0)
        self._sub_label.add_css_class('caption')
        self._sub_label.add_css_class('dim-label')
        self._sub_label.set_ellipsize(Pango.EllipsizeMode.END)
        self._sub_label.set_max_width_chars(40)
        vbox.append(self._sub_label)

        br = station.get('bitrate', '')
        if br:
            badge = Gtk.Label(label=f"{br}k")
            badge.add_css_class('m3-chip')
            box.append(badge)

        self._fav_btn = Gtk.Button()
        self._fav_btn.set_icon_name('m3-star-symbolic' if is_favorite else 'm3-star-outline-symbolic')
        self._fav_btn.add_css_class('flat')
        self._fav_btn.add_css_class('circular')
        self._fav_btn.set_valign(Gtk.Align.CENTER)
        self._fav_btn.set_tooltip_text(fav_tips[bool(is_favorite)])
        if on_toggle_fav:
            self._fav_btn.connect('clicked', lambda btn: on_toggle_fav(station, btn))
        box.append(self._fav_btn)

    def set_favorite(self, is_fav: bool):
        self._fav_btn.set_icon_name('m3-star-symbolic' if is_fav else 'm3-star-outline-symbolic')
        self._fav_btn.set_tooltip_text(self._fav_tips[bool(is_fav)])

    def set_logo_bytes(self, data: bytes):
        self.logo_bytes = data
        pb = _pixbuf_from_bytes(data, 40)
        if pb:
            GLib.idle_add(self._logo.set_from_pixbuf, pb)
# ── Podcast episode row widget ──────────────────────────────────────────────────

class EpisodeRow(Gtk.ListBoxRow):
    """Fila de episodio de podcast: portada, título/fecha+duración, estado
    de escuchado (atenuado) y botón de descarga con 3 estados. El play se
    dispara por 'row-activated' del ListBox contenedor, igual que
    StationRow."""

    def __init__(self, episode: dict, state: dict, on_download=None, on_remove_download=None):
        super().__init__()
        self.episode = episode
        self.logo_bytes = None
        self.set_margin_top(2)
        self.set_margin_bottom(2)

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.set_margin_start(8)
        box.set_margin_end(8)
        box.set_margin_top(6)
        box.set_margin_bottom(6)
        self.set_child(box)

        self._logo = Gtk.Image()
        self._logo.set_pixel_size(40)
        self._logo.set_size_request(40, 40)
        self._logo.set_from_icon_name('m3-podcasts-symbolic')
        box.append(self._logo)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_hexpand(True)
        vbox.set_overflow(Gtk.Overflow.HIDDEN)
        box.append(vbox)

        self._name_label = Gtk.Label(label=episode.get('title', ''))
        self._name_label.set_xalign(0)
        self._name_label.add_css_class('body')
        self._name_label.set_ellipsize(Pango.EllipsizeMode.END)
        self._name_label.set_max_width_chars(40)
        vbox.append(self._name_label)

        meta = fmt_pub_date(episode.get('pub_date', ''))
        dur = episode.get('duration_sec', 0)
        if dur:
            meta = f'{meta} · {fmt_duration_short(dur)}'
        self._sub_label = Gtk.Label(label=meta)
        self._sub_label.set_xalign(0)
        self._sub_label.add_css_class('caption')
        self._sub_label.add_css_class('dim-label')
        self._sub_label.set_ellipsize(Pango.EllipsizeMode.END)
        vbox.append(self._sub_label)

        self._dl_btn = Gtk.Button()
        self._dl_btn.add_css_class('flat')
        self._dl_btn.add_css_class('circular')
        self._dl_btn.set_valign(Gtk.Align.CENTER)
        self._on_download = on_download
        self._on_remove_download = on_remove_download
        self._dl_btn.connect('clicked', self._on_dl_btn_clicked)
        box.append(self._dl_btn)

        self.set_listened(bool(state.get('listened')))
        self.set_download_state(
            'done' if state.get('downloaded_path') else 'none')

    def _on_dl_btn_clicked(self, btn):
        if self._dl_state == 'done':
            if self._on_remove_download:
                self._on_remove_download(self)
        elif self._dl_state == 'none':
            if self._on_download:
                self._on_download(self)
        # 'downloading' → sin acción, el botón está deshabilitado

    def set_listened(self, listened: bool):
        self.listened = listened
        if listened:
            self._name_label.add_css_class('dim-label')
        else:
            self._name_label.remove_css_class('dim-label')

    def set_download_state(self, state: str):
        """state: 'none' | 'downloading' | 'done'."""
        self._dl_state = state
        if state == 'downloading':
            self._dl_btn.set_icon_name('m3-sync-symbolic')
            self._dl_btn.set_tooltip_text(_('Descargando…'))
            self._dl_btn.set_sensitive(False)
        elif state == 'done':
            self._dl_btn.set_icon_name('m3-download-done-symbolic')
            self._dl_btn.set_tooltip_text(_('Descargado — pulsa para eliminar'))
            self._dl_btn.set_sensitive(True)
        else:
            self._dl_btn.set_icon_name('m3-download-symbolic')
            self._dl_btn.set_tooltip_text(_('Descargar para escuchar sin conexión'))
            self._dl_btn.set_sensitive(True)

    def set_logo_bytes(self, data: bytes):
        self.logo_bytes = data
        pb = _pixbuf_from_bytes(data, 40)
        if pb:
            GLib.idle_add(self._logo.set_from_pixbuf, pb)
# ── Genre header row (collapsible section) ────────────────────────────────────

class GenreHeaderRow(Gtk.ListBoxRow):
    """Non-selectable row that works as a clickable collapsible section header.

    Se pliega desde el 'row-activated' de la lista (clic, Intro o Espacio):
    ver toggle()."""

    def __init__(self, genre: str, on_toggle):
        super().__init__()
        self.genre = genre
        self._on_toggle = on_toggle
        self.set_selectable(False)

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.set_margin_start(12)
        box.set_margin_end(8)
        box.set_margin_top(6)
        box.set_margin_bottom(4)
        self.set_child(box)

        if genre == 'Favoritas':
            star_img = Gtk.Image.new_from_icon_name('m3-star-symbolic')
            star_img.add_css_class('warning')
            box.append(star_img)

        # El género es un dato (clave de agrupación y de plegado); solo se
        # traducen los grupos que pone la propia app.
        if genre == NO_GENRE:
            shown = _('Sin género')
        elif genre == 'Favoritas':
            shown = _('Favoritas')
        else:
            shown = genre
        lbl = Gtk.Label(label=shown)
        lbl.add_css_class('heading')
        lbl.set_hexpand(True)
        lbl.set_xalign(0)
        lbl.set_ellipsize(Pango.EllipsizeMode.END)
        box.append(lbl)

        self._arrow = Gtk.Image.new_from_icon_name('m3-expand-more-symbolic')
        box.append(self._arrow)

        self.update_property([Gtk.AccessibleProperty.LABEL], [_('Género {genre}').format(genre=shown)])
        self.update_state([Gtk.AccessibleState.EXPANDED], [True])

    def toggle(self):
        self._on_toggle(self.genre)

    def set_collapsed(self, collapsed: bool):
        self._arrow.set_from_icon_name(
            'm3-chevron-right-symbolic' if collapsed else 'm3-expand-more-symbolic'
        )
        self.update_state([Gtk.AccessibleState.EXPANDED], [not collapsed])
# ── MP3 file row ───────────────────────────────────────────────────────────────

class Mp3Row(Gtk.ListBoxRow):
    def __init__(self, path: str, tags: dict, on_edit=None):
        super().__init__()
        self.path = path
        self.tags = tags

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.set_margin_start(8); box.set_margin_end(8)
        box.set_margin_top(6);   box.set_margin_bottom(6)
        self.set_child(box)

        self._art = Gtk.Image()
        self._art.set_pixel_size(40)
        self._art.set_size_request(40, 40)
        box.append(self._art)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_hexpand(True)
        vbox.set_overflow(Gtk.Overflow.HIDDEN)
        box.append(vbox)

        self._title_lbl = Gtk.Label()
        self._title_lbl.set_xalign(0)
        self._title_lbl.add_css_class('body')
        self._title_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self._title_lbl.set_max_width_chars(28)
        vbox.append(self._title_lbl)

        self._artist_lbl = Gtk.Label()
        self._artist_lbl.set_xalign(0)
        self._artist_lbl.add_css_class('caption')
        self._artist_lbl.add_css_class('dim-label')
        self._artist_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        vbox.append(self._artist_lbl)

        self._edit_btn = Gtk.Button()
        self._edit_btn.set_icon_name('m3-edit-symbolic')
        self._edit_btn.set_tooltip_text(_('Editar etiquetas'))
        self._edit_btn.add_css_class('flat')
        self._edit_btn.add_css_class('circular')
        self._edit_btn.set_valign(Gtk.Align.CENTER)
        if on_edit:
            self._edit_btn.connect('clicked', lambda btn: on_edit(self))
        box.append(self._edit_btn)

        self.refresh(tags)

    def refresh(self, tags: dict):
        """Repaint art/labels after tags dict has changed (e.g. after editing)."""
        self.tags = tags
        if tags.get('cover_data'):
            pb = _pixbuf_from_bytes(tags['cover_data'], 40)
            if pb:
                self._art.set_from_pixbuf(pb)
            else:
                self._art.set_from_icon_name('m3-music-note-symbolic')
        else:
            self._art.set_from_icon_name('m3-music-note-symbolic')

        self._title_lbl.set_text(tags.get('title') or Path(self.path).stem)
        self._artist_lbl.set_text(tags.get('artist', ''))
