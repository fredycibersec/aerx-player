"""Página de inicio: cabecera y tarjetas de emisoras destacadas."""

import zlib

from gi.repository import (
    Gtk, GLib, Pango,
)

from aerx.paths import DATA_DIR
from aerx.ui.common import _pixbuf_from_bytes
from aerx.core import radio_browser
from aerx.i18n import _


class HomeMixin:
    def _build_home_page(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_margin_start(24); box.set_margin_end(24)
        box.set_margin_top(20);   box.set_margin_bottom(16)

        # Hero: banner degradado (torre de radio + cordillera, motivo de la
        # guía de marca) con el saludo superpuesto — como en el mockup,
        # en vez de un simple texto suelto sobre el fondo de la app.
        hero = Gtk.Overlay()
        hero.add_css_class('card')
        hero.set_overflow(Gtk.Overflow.HIDDEN)
        hero.set_size_request(-1, 160)
        hero.set_margin_bottom(16)

        hero_pic = Gtk.Picture.new_for_filename(str(DATA_DIR / 'hero-banner.png'))
        hero_pic.set_content_fit(Gtk.ContentFit.COVER)
        hero_pic.set_can_shrink(True)
        # Sin esto, Picture se dimensiona según su propio aspecto (más alto
        # que los 160px del hero) en vez de rellenar la caja entera, y
        # content_fit=COVER nunca llega a recortar — se veía el fondo del
        # .card asomando por arriba/abajo de la imagen.
        hero_pic.set_hexpand(True)
        hero_pic.set_vexpand(True)
        hero.set_child(hero_pic)

        # Logo arriba a la izquierda, alineado con el texto de abajo (mismo
        # margen izquierdo) para que ambos lean como una sola columna.
        hero_logo = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        hero_logo.set_valign(Gtk.Align.START)
        hero_logo.set_halign(Gtk.Align.START)
        hero_logo.set_margin_start(20); hero_logo.set_margin_top(16)

        hero_logo_icon = Gtk.Image.new_from_file(str(DATA_DIR / 'icons' / 'aerx-mark.svg'))
        hero_logo_icon.set_pixel_size(51)
        hero_logo.append(hero_logo_icon)

        hero_logo_label = Gtk.Label(label='ÆRx')
        hero_logo_label.add_css_class('m3-hero-logo-text')
        hero_logo_label.add_css_class('m3-hero-title')
        hero_logo.append(hero_logo_label)

        hero.add_overlay(hero_logo)

        hero_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        hero_text.set_valign(Gtk.Align.END)
        hero_text.set_halign(Gtk.Align.START)
        hero_text.set_margin_start(20); hero_text.set_margin_bottom(16)

        greeting = Gtk.Label(label=_('Buenas vibras'))
        greeting.add_css_class('title-1')
        greeting.add_css_class('m3-hero-title')
        greeting.set_xalign(0)
        hero_text.append(greeting)

        subtitle = Gtk.Label(label=_('Radio y Audio, sin fronteras.'))
        subtitle.add_css_class('body')
        subtitle.add_css_class('m3-hero-subtitle')
        subtitle.set_xalign(0)
        hero_text.append(subtitle)

        hero.add_overlay(hero_text)
        box.append(hero)

        section_lbl = Gtk.Label(label=_('Emisoras destacadas'))
        section_lbl.add_css_class('heading')
        section_lbl.set_xalign(0)
        section_lbl.set_margin_bottom(8)
        box.append(section_lbl)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)

        self._home_flowbox = Gtk.FlowBox()
        self._home_flowbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self._home_flowbox.set_homogeneous(True)
        self._home_flowbox.set_row_spacing(12)
        self._home_flowbox.set_column_spacing(12)
        self._home_flowbox.set_max_children_per_line(6)
        self._home_flowbox.set_valign(Gtk.Align.START)
        scroll.set_child(self._home_flowbox)
        box.append(scroll)

        return box
    _CARD_ART_PALETTE = (
        'm3-card-art-1', 'm3-card-art-2', 'm3-card-art-3',
        'm3-card-art-4', 'm3-card-art-5', 'm3-card-art-6',
    )
    def _build_station_card(self, station: dict) -> Gtk.Widget:
        """M3 '.card' tile for the Home grid, styled after the ÆRx brand
        mockup: a full-bleed colour block (deterministic per station) fills
        the top of the tile with the station logo centered on it; name +
        genre sit below as a left-aligned caption on the card surface. One
        tile that reads as art + caption, not an icon and a text pill
        stacked as separate stickers."""
        card = Gtk.Button()
        card.add_css_class('flat')
        card.set_tooltip_text(station.get('name', ''))

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.add_css_class('card')
        outer.set_overflow(Gtk.Overflow.HIDDEN)
        outer.set_size_request(140, -1)

        name = station.get('name', '')
        palette = self._CARD_ART_PALETTE[
            zlib.crc32(name.encode('utf-8')) % len(self._CARD_ART_PALETTE)
        ]
        art = Gtk.Box(halign=Gtk.Align.FILL, valign=Gtk.Align.FILL)
        art.set_hexpand(True)
        art.add_css_class('m3-card-art')
        art.add_css_class(palette)
        art.set_size_request(-1, 96)

        img = Gtk.Image.new_from_icon_name('m3-radio-symbolic')
        img.set_pixel_size(40)
        img.set_halign(Gtk.Align.CENTER)
        img.set_valign(Gtk.Align.CENTER)
        img.set_hexpand(True)
        img.set_vexpand(True)
        art.append(img)
        outer.append(art)

        text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        text_box.set_margin_top(8); text_box.set_margin_bottom(10)
        text_box.set_margin_start(10); text_box.set_margin_end(10)

        name_label = Gtk.Label(label=name)
        name_label.add_css_class('body')
        name_label.set_ellipsize(Pango.EllipsizeMode.END)
        name_label.set_max_width_chars(15)
        name_label.set_xalign(0)
        text_box.append(name_label)

        genre = station.get('genre', '')
        if isinstance(genre, list):
            genre = ', '.join(genre[:1])
        genre_label = Gtk.Label(label=str(genre)[:20] if genre else '​')
        genre_label.add_css_class('caption')
        genre_label.add_css_class('dim-label')
        genre_label.set_ellipsize(Pango.EllipsizeMode.END)
        genre_label.set_max_width_chars(18)
        genre_label.set_xalign(0)
        text_box.append(genre_label)

        outer.append(text_box)

        card.set_child(outer)
        card.connect('clicked', lambda _b, s=station: self._on_home_card_clicked(s))

        favicon = station.get('favicon') or station.get('favicon_url', '')
        if favicon and favicon.startswith('http'):
            radio_browser.fetch_image(
                favicon,
                lambda data, err, im=img: self._set_card_logo(im, data),
            )
        return card
    def _set_card_logo(self, img: Gtk.Image, data: bytes):
        if not data:
            return
        pb = _pixbuf_from_bytes(data, 64)
        if pb:
            GLib.idle_add(img.set_from_pixbuf, pb)
    def _on_home_card_clicked(self, station: dict):
        row = self._station_rows.get(station.get('url', ''))
        if row:
            self._nav_list.select_row(self._nav_rows['radio'])
            self._on_station_activated(self._radio_list, row)
    def _refresh_home_cards(self):
        if self._home_flowbox is None:
            return
        while child := self._home_flowbox.get_first_child():
            self._home_flowbox.remove(child)
        stations = [
            self._station_rows[u].station for u in self._favorites
            if u in self._station_rows
        ]
        if not stations:
            stations = [row.station for row in list(self._station_rows.values())[:12]]
        for station in stations:
            self._home_flowbox.append(self._build_station_card(station))
