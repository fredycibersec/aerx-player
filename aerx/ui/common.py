"""Utilidades de interfaz compartidas: pixbufs, difuminado de carátulas y constantes de tamaño."""

import logging

from gi.repository import (
    Gtk, Adw, GLib, GdkPixbuf, Gdk,
)

from aerx.core import netsafe

log = logging.getLogger('aerx')


_HAS_OVERLAY_SPLIT = hasattr(Adw, 'OverlaySplitView')
_HAS_BREAKPOINT    = hasattr(Adw, 'Breakpoint')
# ── Helpers ────────────────────────────────────────────────────────────────────

def a11y_label(widget: Gtk.Widget, text: str) -> None:
    """Nombre que leen los lectores de pantalla. En un botón con texto
    (set_label) GTK usa ese texto aunque se le dé otra etiqueta, así que
    primero se quita la relación «etiquetado por»."""
    widget.reset_relation(Gtk.AccessibleRelation.LABELLED_BY)
    widget.update_property([Gtk.AccessibleProperty.LABEL], [text])


def a11y_value(scale: Gtk.Widget, text: str) -> None:
    """Valor legible de una barra («1:23 de 4:56», «75 %») en vez de 0,28."""
    scale.update_property([Gtk.AccessibleProperty.VALUE_TEXT], [text])


def _pixbuf_from_bytes(data: bytes, size: int = 200) -> GdkPixbuf.Pixbuf | None:
    if not netsafe.is_safe_image(data):
        return None
    try:
        loader = GdkPixbuf.PixbufLoader.new_with_type(netsafe.image_kind(data))

        # Reduce al decodificar conservando la proporción (set_size(size,
        # size) a secas deformaba las carátulas no cuadradas).
        def _on_size_prepared(ldr, w, h):
            if w > netsafe.MAX_IMAGE_SIDE or h > netsafe.MAX_IMAGE_SIDE:
                raise ValueError('imagen demasiado grande')
            if w > size or h > size:
                scale = size / max(w, h)
                ldr.set_size(max(1, int(w * scale)), max(1, int(h * scale)))
        loader.connect('size-prepared', _on_size_prepared)

        loader.write(data)
        try:
            loader.close()
        except GLib.Error:
            # Muchas carátulas incrustadas traen bytes de relleno o un final
            # truncado: close() se queja, pero la imagen ya está decodificada.
            pass
        pb = loader.get_pixbuf()
        if pb:
            w, h = pb.get_width(), pb.get_height()
            if w < 1 or h < 1:
                return None
            scale = size / max(w, h)
            nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
            if nw != w or nh != h:
                pb = pb.scale_simple(nw, nh, GdkPixbuf.InterpType.BILINEAR)
            return pb
    except Exception:
        log.debug('Error ignorado', exc_info=True)
    return None
def _placeholder_pixbuf(icon_name: str, size: int = 64) -> GdkPixbuf.Pixbuf | None:
    theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
    info  = theme.lookup_icon(icon_name, None, size, 1,
                              Gtk.TextDirection.NONE, 0)
    return info.load_icon() if info else None
# ── Fullscreen cover background (blur + oscurecido) ────────────────────────────

_FULLSCREEN_MIN_SIDE = 150   # lado menor mínimo (px) para activar el fondo a pantalla completa
                              # (los favicons reales de emisoras rara vez superan 180-192px —p.ej.
                              # apple-touch-icon-192x192—, así que un umbral de 500px no se
                              # cumplía casi nunca; al ir siempre desenfocado, una fuente más
                              # pequeña sigue quedando bien)
_COVER_BLUR_FACTOR    = 5    # downscale por pasada (pirámide iterativa, no un solo salto agresivo)
_COVER_BLUR_PASSES    = 5    # nº de pasadas de downscale+upscale acumulativas
_MINI_WINDOW_SIZE     = (300, 480)   # tamaño de ventana en modo mini (ancho, alto)
_NORMAL_MIN_SIZE      = (480, 500)   # mínimo de la ventana en modo normal (ver __init__)
# Anillo ambiental del modo mini: (radio del hueco, grosor). El art_frame
# mide ~134px (120 de imagen + 2×6 de margen + borde), así que el hueco va a
# la mitad con unos píxeles de holgura — misma proporción que el de la vista
# normal (94, 24) para su carátula de 176px.
_MINI_HALO_GEOMETRY   = (72, 18)
_COVER_BG_CSS = b"""
.cover-dim-layer {
    background-color: rgba(0, 0, 0, 0.55);
}
.now-playing-translucent {
    background-color: transparent;
}
.mini-player-solid-bg {
    background-color: @card_bg_color;
}
"""
def _blur_pixbuf(pb: GdkPixbuf.Pixbuf, factor: int = _COVER_BLUR_FACTOR,
                  passes: int = _COVER_BLUR_PASSES) -> GdkPixbuf.Pixbuf:
    """Cheap blur via a small iterative downscale/upscale pyramid. No new deps.

    Each pass shrinks by a mild factor and rescales back to native size —
    repeated mild passes approximate a real gaussian blur (smooth, rich
    color) far better than one aggressive downscale+upscale jump, which
    looks flat/"low-res"/patchy instead of properly blurred.
    """
    w, h = pb.get_width(), pb.get_height()
    cur = pb
    for _ in range(passes):
        cw, ch = cur.get_width(), cur.get_height()
        small = cur.scale_simple(max(1, cw // factor), max(1, ch // factor), GdkPixbuf.InterpType.BILINEAR)
        cur = small.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
    return cur
def _cover_native_pixbuf(cover_data: bytes) -> GdkPixbuf.Pixbuf | None:
    """Decode cover_data once, at native resolution."""
    if not netsafe.is_safe_image(cover_data):
        return None
    try:
        loader = GdkPixbuf.PixbufLoader.new_with_type(netsafe.image_kind(cover_data))

        def _on_size_prepared(_ldr, w, h):
            if w > netsafe.MAX_IMAGE_SIDE or h > netsafe.MAX_IMAGE_SIDE:
                raise ValueError('imagen demasiado grande')
        loader.connect('size-prepared', _on_size_prepared)
        loader.write(cover_data)
        try:
            loader.close()
        except GLib.Error:
            pass
        return loader.get_pixbuf()
    except Exception:
        return None
