"""Carátula: fondo difuminado, modo pantalla completa y pixbufs de portada."""


from gi.repository import (
    Gtk, GdkPixbuf, Gdk,
)

from aerx.ui.common import _COVER_BG_CSS, _FULLSCREEN_MIN_SIDE, _blur_pixbuf, _cover_native_pixbuf, _pixbuf_from_bytes


class CoverMixin:
    # ── UI construction ────────────────────────────────────────────────────────

    def _install_cover_bg_css(self):
        provider = Gtk.CssProvider()
        provider.load_from_data(_COVER_BG_CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
    @staticmethod
    def _blurred_cover_bg(cover_data: bytes | None) -> GdkPixbuf.Pixbuf | None:
        """Carátula nativa desenfocada apta como fondo, o None si no hay
        carátula o es demasiado pequeña (entonces toca fondo sólido)."""
        if not cover_data:
            return None
        native_pb = _cover_native_pixbuf(cover_data)
        if native_pb and min(native_pb.get_width(), native_pb.get_height()) >= _FULLSCREEN_MIN_SIDE:
            return _blur_pixbuf(native_pb)
        return None
    def _apply_blurred_bg(self, blurred):
        """Aplica (o quita) el fondo a pantalla completa a partir de un
        pixbuf ya desenfocado (o None). Separado de _update_cover_display_mode
        para poder reutilizar un blur ya calculado en vez de recalcularlo."""
        self._cover_fullscreen_active = blurred is not None
        if blurred is not None:
            self._cover_bg_picture.set_pixbuf(blurred)
            self._cover_bg_picture.set_visible(True)
            self._cover_dim_layer.set_visible(True)
        else:
            self._cover_bg_picture.set_visible(False)
            self._cover_dim_layer.set_visible(False)
    def _apply_blurred_mini_bg(self, blurred):
        """Igual que _apply_blurred_bg pero para el fondo del mini-reproductor
        (sin depender del sidebar: si no hay blur apto, cae a fondo sólido)."""
        if blurred is not None:
            self._mini_bg_picture.set_pixbuf(blurred)
            self._mini_bg_picture.set_visible(True)
            self._mini_dim_layer.set_visible(True)
            self._mini_solid_bg.set_visible(False)
        else:
            self._mini_bg_picture.set_visible(False)
            self._mini_dim_layer.set_visible(False)
            self._mini_solid_bg.set_visible(True)
    def _refresh_cover_backgrounds(self):
        """Recalcula el/los fondo(s) desenfocados a partir de
        self._current_cover_data — el blur (caro: 5 pasadas de downscale/
        upscale) se calcula como máximo una vez aunque haga falta tanto
        para el fondo a pantalla completa como para el del mini-reproductor."""
        blurred = self._blurred_cover_bg(self._current_cover_data)
        show_sidebar = self._split_view.get_show_sidebar() if self._split_view else True
        self._apply_blurred_bg(blurred if not show_sidebar else None)
        if self._mini_mode:
            self._apply_blurred_mini_bg(blurred)
    def _update_cover_display_mode(self):
        """Reevalúa el fondo a pantalla completa sin que haya cambiado la
        carátula (p.ej. al mostrar/ocultar el sidebar)."""
        self._refresh_cover_backgrounds()
    def _apply_cover_pixbuf(self, pb, fallback_icon: str):
        """Aplica una carátula (o el icono de respaldo si no hay pixbuf) a
        la vez en la vista normal y en el mini-reproductor, y refresca los
        fondos desenfocados de ambos. Punto único para esto — repartir el
        set_from_pixbuf/set_from_icon_name por cada sitio que carga una
        carátula (radio/mp3/podcast/ICY) es como se quedó el mini-cover sin
        actualizar la primera vez: alguno de esos sitios no lo tocaba."""
        if pb:
            self._cover_image.set_from_pixbuf(pb)
            self._mini_cover_image.set_from_pixbuf(pb)
        else:
            self._cover_image.set_from_icon_name(fallback_icon)
            self._cover_image.set_pixel_size(160)
            self._mini_cover_image.set_from_icon_name(fallback_icon)
            self._mini_cover_image.set_pixel_size(120)
        self._refresh_cover_backgrounds()
        self._mpris_update()
    def _set_cover_from_bytes(self, data: bytes):
        pb = _pixbuf_from_bytes(data, 160)
        self._current_cover_data = data
        self._apply_cover_pixbuf(pb, 'm3-radio-symbolic')
