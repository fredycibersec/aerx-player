"""Editor de etiquetas y carátula de los archivos locales."""

import threading
import urllib.parse
from pathlib import Path

from gi.repository import (
    Gtk, Adw, GLib, Gio,
)

from aerx.ui.common import _pixbuf_from_bytes, a11y_label
from aerx.core import cover_lookup
from aerx.core import metadata as meta_mod
from aerx.i18n import _


class TagEditorMixin:
    # ── Editar etiquetas MP3 ────────────────────────────────────────────────────

    def _on_edit_mp3_tags(self, row):
        tags = row.tags
        dialog = Adw.MessageDialog(transient_for=self, heading=_('Editar etiquetas'))
        dialog.add_response('cancel', _('Cancelar'))
        dialog.add_response('save', _('Guardar'))
        dialog.set_response_appearance('save', Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response('save')

        pending = {'cover_data': tags.get('cover_data'), 'cover_mime': 'image/jpeg'}

        form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        form.set_margin_top(8)

        preview_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        preview_row.set_halign(Gtk.Align.CENTER)

        preview_img = Gtk.Image()
        preview_img.set_pixel_size(96)
        preview_img.set_size_request(96, 96)
        preview_row.append(preview_img)

        cover_btns = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        cover_btns.set_valign(Gtk.Align.CENTER)
        choose_btn = Gtk.Button(label=_('Elegir imagen…'))
        cover_btns.append(choose_btn)
        auto_btn = Gtk.Button(label=_('Buscar carátula e info…'))
        cover_btns.append(auto_btn)
        status_lbl = Gtk.Label(label='')
        status_lbl.add_css_class('caption')
        status_lbl.add_css_class('dim-label')
        cover_btns.append(status_lbl)
        preview_row.append(cover_btns)
        form.append(preview_row)

        def _labeled_entry(hint: str, value: str) -> Gtk.Entry:
            entry = Gtk.Entry()
            entry.set_text(value)
            entry.set_hexpand(True)
            a11y_label(entry, hint)

            hint_lbl = Gtk.Label(label=hint)
            hint_lbl.add_css_class('caption')
            hint_lbl.add_css_class('dim-label')
            hint_lbl.set_width_chars(10)
            hint_lbl.set_xalign(0)

            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row_box.append(entry)
            row_box.append(hint_lbl)
            form.append(row_box)
            return entry

        title_e  = _labeled_entry(_('Título'),      tags.get('title') or Path(row.path).stem)
        artist_e = _labeled_entry(_('Artista'),     tags.get('artist', ''))
        album_e  = _labeled_entry(_('Álbum'),       tags.get('album', ''))
        track_e  = _labeled_entry(_('Nº de pista'), tags.get('track', ''))

        dialog.set_extra_child(form)

        def _apply_cover(data, mime):
            pending['cover_data'] = data
            pending['cover_mime'] = mime
            pb = _pixbuf_from_bytes(data, 96) if data else None
            if pb:
                preview_img.set_from_pixbuf(pb)
            else:
                preview_img.set_from_icon_name('m3-music-note-symbolic')

        _apply_cover(pending['cover_data'], pending['cover_mime'])

        def _on_choose_cover(_btn):
            file_dialog = Gtk.FileDialog()
            file_dialog.set_title(_('Elegir imagen de carátula'))
            img_filter = Gtk.FileFilter()
            img_filter.set_name(_('Imágenes'))
            for ext in ('*.jpg', '*.jpeg', '*.png', '*.webp'):
                img_filter.add_pattern(ext)
            filters = Gio.ListStore.new(Gtk.FileFilter)
            filters.append(img_filter)
            file_dialog.set_filters(filters)

            def _on_image_chosen(fd, result):
                try:
                    gfile = fd.open_finish(result)
                except Exception:
                    return
                if not gfile:
                    return
                path = gfile.get_path()
                try:
                    _ok, data, _etag = gfile.load_contents()
                except Exception:
                    return
                ctype, _uncertain = Gio.content_type_guess(path, data)
                mime = Gio.content_type_get_mime_type(ctype) if ctype else 'image/jpeg'
                _apply_cover(data, mime or 'image/jpeg')

            file_dialog.open(self, None, _on_image_chosen)

        choose_btn.connect('clicked', _on_choose_cover)

        def _on_auto_search(_btn):
            auto_btn.set_sensitive(False)
            status_lbl.set_text(_('Buscando…'))

            def _cb(result, error):
                def _apply():
                    auto_btn.set_sensitive(True)
                    if error:
                        status_lbl.set_text(_('Error en la búsqueda'))
                    elif not result:
                        status_lbl.set_text(_('Sin resultados'))
                    else:
                        if result.get('title') and not title_e.get_text().strip():
                            title_e.set_text(result['title'])
                        if result.get('artist') and not artist_e.get_text().strip():
                            artist_e.set_text(result['artist'])
                        if result.get('album') and not album_e.get_text().strip():
                            album_e.set_text(result['album'])
                        if result.get('cover_data'):
                            _apply_cover(result['cover_data'], result.get('cover_mime', 'image/jpeg'))
                        status_lbl.set_text(_('Datos encontrados'))
                    return GLib.SOURCE_REMOVE
                GLib.idle_add(_apply)

            cover_lookup.search(artist_e.get_text().strip(), title_e.get_text().strip(),
                                 album_e.get_text().strip(), _cb)

        auto_btn.connect('clicked', _on_auto_search)

        dialog.connect('response', lambda d, r: self._on_edit_mp3_tags_response(
            d, r, row, pending, title_e, artist_e, album_e, track_e))
        dialog.present()
    def _on_edit_mp3_tags_response(self, _dialog, response, row, pending,
                                    title_e, artist_e, album_e, track_e):
        if response != 'save':
            return

        title  = title_e.get_text().strip()
        artist = artist_e.get_text().strip()
        album  = album_e.get_text().strip()
        track  = track_e.get_text().strip()
        cover_data = pending.get('cover_data')
        cover_mime = pending.get('cover_mime', 'image/jpeg')

        # Si el fichero está cargado en el reproductor hay que liberarlo antes de
        # reescribirlo: GStreamer mantiene el fichero abierto y una escritura
        # concurrente (sobre todo si cambia de tamaño, p.ej. al incrustar una
        # carátula nueva) corrompe el stream en curso con un
        # "gst-stream-error-quark: Internal data stream error".
        editing_current_track = not self._is_radio and self._current_file == row.path
        was_playing = editing_current_track and self._player.is_playing
        if editing_current_track:
            self._player.stop()

        def _work():
            try:
                meta_mod.write_tags(row.path, title, artist, album, track,
                                     cover_data, cover_mime)
                error = None
            except meta_mod.TagWriteError as exc:
                error = str(exc)
            GLib.idle_add(self._on_tags_saved, row, error, title, artist, album, track,
                          cover_data, editing_current_track, was_playing)

        threading.Thread(target=_work, daemon=True).start()
    def _on_tags_saved(self, row, error, title, artist, album, track, cover_data,
                        editing_current_track=False, was_playing=False):
        if error:
            self._toast_overlay.add_toast(Adw.Toast(use_markup=False, title=_('No se pudo guardar: {error}').format(error=error)))
            return GLib.SOURCE_REMOVE

        new_tags = dict(row.tags)
        new_tags['title']      = title
        new_tags['artist']     = artist
        new_tags['album']      = album
        new_tags['track']      = track
        new_tags['cover_data'] = cover_data
        row.refresh(new_tags)

        if editing_current_track:
            self._title_label.set_text(title or Path(row.path).stem)
            self._artist_label.set_text(artist)
            self._album_label.set_text(album)
            self._current_cover_data = cover_data
            pb = _pixbuf_from_bytes(cover_data, 160) if cover_data else None
            if pb:
                self._cover_image.set_from_pixbuf(pb)
            else:
                self._cover_image.set_from_icon_name('m3-music-note-symbolic')
                self._cover_image.set_pixel_size(160)
            self._update_cover_display_mode()
            chips = {}
            if album: chips[_('Álbum')] = album
            if track: chips[_('Pista')] = track
            self._update_meta_chips(chips)
            if was_playing:
                # Recargar el fichero (ya reescrito) desde el principio
                uri = 'file://' + urllib.parse.quote(row.path)
                self._player.play(uri)

        self._save_mp3_cache_now()
        toast = Adw.Toast(use_markup=False, title=_('Etiquetas guardadas'))
        toast.set_timeout(2)
        self._toast_overlay.add_toast(toast)
        return GLib.SOURCE_REMOVE
