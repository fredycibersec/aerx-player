"""Música local: carpeta, escaneo, caché persistente, orden y filtro."""

import base64
import threading
from pathlib import Path

from gi.repository import (
    Gtk, Adw, GLib, Gio, Pango,
)

from aerx.ui.rows import Mp3Row
from aerx.ui.common import a11y_label, _pixbuf_from_bytes
from aerx.storage import load_mp3_cache, save_config, save_mp3_cache
from aerx.core import metadata as meta_mod
from aerx.i18n import _, ngettext


class LocalMusicMixin:
    def _build_mp3_page(self):
        mp3_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        # Folder selector row
        folder_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        folder_bar.set_margin_start(8); folder_bar.set_margin_end(8)
        folder_bar.set_margin_top(8);   folder_bar.set_margin_bottom(4)

        folder_icon = Gtk.Image.new_from_icon_name('m3-library-music-symbolic')
        folder_bar.append(folder_icon)

        self._folder_label = Gtk.Label(label=self._music_folder)
        self._folder_label.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self._folder_label.set_hexpand(True)
        self._folder_label.set_xalign(0)
        self._folder_label.add_css_class('caption')
        folder_bar.append(self._folder_label)

        choose_btn = Gtk.Button()
        choose_btn.set_icon_name('m3-folder-open-symbolic')
        choose_btn.set_tooltip_text(_('Elegir carpeta de música'))
        choose_btn.add_css_class('flat')
        choose_btn.connect('clicked', self._on_choose_folder)
        folder_bar.append(choose_btn)

        self._scan_btn = Gtk.Button()
        self._scan_btn.set_icon_name('m3-refresh-symbolic')
        self._scan_btn.set_tooltip_text(_('Escanear carpeta de música y subcarpetas'))
        self._scan_btn.add_css_class('flat')
        self._scan_btn.connect('clicked', self._on_scan_folder)
        folder_bar.append(self._scan_btn)

        mp3_box.append(folder_bar)
        mp3_box.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))

        # Search + clear
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        bar.set_margin_start(8); bar.set_margin_end(8)
        bar.set_margin_top(4);   bar.set_margin_bottom(4)

        self._mp3_search = Gtk.SearchEntry()
        self._mp3_search.set_placeholder_text(_('Buscar pista…'))
        a11y_label(self._mp3_search, _('Buscar pista'))
        self._mp3_search.set_hexpand(True)
        self._mp3_search.connect('search-changed', self._filter_mp3)
        bar.append(self._mp3_search)

        clear_btn = Gtk.Button(label=_('Limpiar'))
        clear_btn.add_css_class('flat')
        clear_btn.connect('clicked', self._clear_mp3_list)
        bar.append(clear_btn)

        self._mp3_sort_btn = Gtk.Button()
        self._mp3_sort_btn.set_icon_name('m3-sort-alpha-symbolic')
        self._mp3_sort_btn.set_tooltip_text(_('Ordenar: Nombre de archivo'))
        self._mp3_sort_btn.add_css_class('flat')
        self._mp3_sort_btn.connect('clicked', self._on_mp3_sort_toggle)
        bar.append(self._mp3_sort_btn)

        mp3_box.append(bar)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)

        self._mp3_list = Gtk.ListBox()
        self._mp3_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._mp3_list.add_css_class('boxed-list')
        self._mp3_list.set_margin_start(8)
        self._mp3_list.set_margin_end(8)
        self._mp3_list.set_margin_bottom(8)
        self._mp3_list.connect('row-activated', self._on_mp3_activated)
        self._mp3_list.set_filter_func(self._mp3_filter_func)
        self._mp3_list.set_sort_func(self._mp3_sort_func)
        scroll.set_child(self._mp3_list)
        mp3_box.append(scroll)

        return mp3_box
    # ── Persistent MP3 loading ─────────────────────────────────────────────────

    def _load_persistent_mp3s(self):
        cached = load_mp3_cache()
        if not cached:
            return
        valid = [t for t in cached if t.get('path') and Path(t['path']).is_file()]
        if len(valid) != len(cached):
            threading.Thread(target=lambda: save_mp3_cache(valid), daemon=True).start()
        for track in valid:
            path = track['path']
            if path not in self._known_paths:
                thumb_b64  = track.get('thumbnail', '')
                cover_data = base64.b64decode(thumb_b64) if thumb_b64 else None
                tags = {
                    'title':      track.get('title', '') or Path(path).stem,
                    'artist':     track.get('artist', ''),
                    'album':      track.get('album', ''),
                    'track':      track.get('track', ''),
                    'cover_data': cover_data,
                }
                self._add_mp3_row(path, tags)
        self._refill_missing_covers([t['path'] for t in valid if not t.get('thumbnail')])
    def _refill_missing_covers(self, paths: list):
        """Vuelve a leer la carátula de las pistas que la caché guardó sin
        miniatura. Una pista ya conocida no se relee al escanear, así que si
        alguna vez entró sin carátula (p. ej. con mutagen sin instalar tras
        actualizar Python) se quedaba así para siempre."""
        if not paths or not meta_mod.HAS_MUTAGEN:
            return

        def _work():
            found = []
            for path in paths:
                cover = meta_mod.read_tags(path).get('cover_data')
                if cover:
                    found.append((path, cover))
            if found:
                GLib.idle_add(self._apply_refilled_covers, found)

        threading.Thread(target=_work, daemon=True).start()
    def _apply_refilled_covers(self, found: list):
        by_path = dict(found)
        i = 0
        while (row := self._mp3_list.get_row_at_index(i)) is not None:
            if isinstance(row, Mp3Row) and row.path in by_path and not row.tags.get('cover_data'):
                row.refresh({**row.tags, 'cover_data': by_path[row.path]})
            i += 1
        self._schedule_mp3_cache_save()
        return GLib.SOURCE_REMOVE
    def _schedule_mp3_cache_save(self, delay_ms: int = 2000):
        if self._cache_save_timer:
            GLib.source_remove(self._cache_save_timer)
        self._cache_save_timer = GLib.timeout_add(delay_ms, self._save_mp3_cache_now)
    # ── Music folder ───────────────────────────────────────────────────────────

    def _on_choose_folder(self, _btn):
        dialog = Gtk.FileDialog()
        dialog.set_title(_('Elegir carpeta de música'))
        initial = Path(self._music_folder)
        if not initial.is_dir():
            initial = Path.home()
        dialog.set_initial_folder(Gio.File.new_for_path(str(initial)))
        dialog.select_folder(self, None, self._on_folder_selected)
    def _on_folder_selected(self, dialog, result):
        try:
            folder = dialog.select_folder_finish(result)
        except Exception:
            return
        if folder:
            path = folder.get_path()
            if path:
                self._music_folder = path
                self._folder_label.set_text(path)
                self._config['music_folder'] = path
                threading.Thread(
                    target=lambda: save_config(self._config), daemon=True
                ).start()
    def _on_scan_folder(self, _btn):
        folder = Path(self._music_folder)
        if not folder.is_dir():
            toast = Adw.Toast(use_markup=False, title=_('Carpeta no encontrada: {folder}').format(
                folder=self._music_folder))
            self._toast_overlay.add_toast(toast)
            return

        self._scan_btn.set_sensitive(False)
        self._scan_btn.set_icon_name('m3-autorenew-symbolic')

        def _scan():
            exts     = {'.mp3', '.flac', '.ogg', '.m4a', '.aac', '.wav', '.opus'}
            snapshot = set(self._known_paths)
            to_add   = [
                str(p) for p in sorted(folder.rglob('*'))
                if p.is_file() and p.suffix.lower() in exts and str(p) not in snapshot
            ]
            for path in to_add:
                tags = meta_mod.read_tags(path)
                GLib.idle_add(self._add_mp3_row, path, tags)
            GLib.idle_add(self._on_scan_done, len(to_add))

        threading.Thread(target=_scan, daemon=True).start()
    def _on_scan_done(self, added: int):
        self._scan_btn.set_sensitive(True)
        self._scan_btn.set_icon_name('m3-refresh-symbolic')
        self._save_mp3_cache_now()
        if added:
            msg = ngettext(
                'Se encontró {count} canción nueva (incluyendo subcarpetas)',
                'Se encontraron {count} canciones nuevas (incluyendo subcarpetas)',
                added).format(count=added)
        else:
            msg = _('No hay canciones nuevas')
        self._toast_overlay.add_toast(Adw.Toast(use_markup=False, title=msg))
    def _collect_mp3_rows(self) -> list:
        """Return list of dicts with row data; must be called from main thread."""
        rows = []
        i = 0
        while True:
            row = self._mp3_list.get_row_at_index(i)
            if row is None:
                break
            if isinstance(row, Mp3Row):
                rows.append({
                    'path':       row.path,
                    'title':      row.tags.get('title', ''),
                    'artist':     row.tags.get('artist', ''),
                    'album':      row.tags.get('album', ''),
                    'track':      row.tags.get('track', ''),
                    'cover_data': row.tags.get('cover_data'),
                })
            i += 1
        return rows
    @staticmethod
    def _encode_thumbnail(cover_data: bytes | None) -> str:
        """Scale cover to 40×40 PNG and base64-encode it for the cache."""
        if not cover_data:
            return ''
        pb = _pixbuf_from_bytes(cover_data, 40)
        if not pb:
            return ''
        try:
            ok, buf = pb.save_to_bufferv('png', [], [])
            return base64.b64encode(buf).decode('ascii') if ok else ''
        except Exception:
            return ''
    def _save_mp3_cache_now(self):
        if self._cache_save_timer:
            GLib.source_remove(self._cache_save_timer)
            self._cache_save_timer = None
        rows = self._collect_mp3_rows()

        def _work():
            tracks = []
            for d in rows:
                cover = d.pop('cover_data')
                d['thumbnail'] = self._encode_thumbnail(cover)
                tracks.append(d)
            save_mp3_cache(tracks)

        threading.Thread(target=_work, daemon=True).start()
        return GLib.SOURCE_REMOVE
    def _save_mp3_cache_sync(self):
        """Synchronous save – called from close-request handler."""
        if self._cache_save_timer:
            GLib.source_remove(self._cache_save_timer)
            self._cache_save_timer = None
        rows = self._collect_mp3_rows()
        tracks = []
        for d in rows:
            cover = d.pop('cover_data')
            d['thumbnail'] = self._encode_thumbnail(cover)
            tracks.append(d)
        save_mp3_cache(tracks)
    def _mp3_filter_func(self, row):
        query = self._mp3_search.get_text().lower().strip()
        if not query:
            return True
        title  = row.tags.get('title', '').lower()
        artist = row.tags.get('artist', '').lower()
        album  = row.tags.get('album', '').lower()
        name   = Path(row.path).name.lower()
        return query in title or query in artist or query in album or query in name
    def _filter_mp3(self, _widget):
        self._mp3_list.invalidate_filter()
    # ── Open MP3 files dialog ──────────────────────────────────────────────────

    def _on_open_files(self, _btn):
        dialog = Gtk.FileDialog()
        dialog.set_title(_('Abrir archivos de audio'))

        filter_audio = Gtk.FileFilter()
        filter_audio.set_name(_('Audio (MP3, FLAC, OGG, AAC)'))
        for ext in ('*.mp3', '*.flac', '*.ogg', '*.m4a', '*.aac', '*.wav', '*.opus'):
            filter_audio.add_pattern(ext)

        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(filter_audio)
        dialog.set_filters(filters)
        dialog.open_multiple(self, None, self._on_files_selected)
    def _on_files_selected(self, dialog, result):
        try:
            files = dialog.open_multiple_finish(result)
        except Exception:
            return
        if not files:
            return
        self._nav_list.select_row(self._nav_rows['local'])

        def _load_in_background():
            for i in range(files.get_n_items()):
                gfile = files.get_item(i)
                path  = gfile.get_path()
                if path:
                    tags = meta_mod.read_tags(path)
                    GLib.idle_add(self._add_mp3_row, path, tags)
            GLib.idle_add(self._save_mp3_cache_now)

        threading.Thread(target=_load_in_background, daemon=True).start()
    def _add_mp3_row(self, path: str, tags: dict):
        if path in self._known_paths:
            return
        self._known_paths.add(path)
        row = Mp3Row(path, tags, on_edit=self._on_edit_mp3_tags)
        self._mp3_list.append(row)
    def _clear_mp3_list(self, _btn):
        while row := self._mp3_list.get_first_child():
            self._mp3_list.remove(row)
        self._known_paths.clear()
        threading.Thread(target=lambda: save_mp3_cache([]), daemon=True).start()
    # ── Ordenar MP3 ───────────────────────────────────────────────────────────

    _MP3_SORT_MODES = [
        ('filename', 'm3-sort-alpha-symbolic', _('Ordenar: Nombre de archivo')),
        ('title',    'm3-title-symbolic',      _('Ordenar: Título')),
        ('artist',   'm3-person-symbolic',     _('Ordenar: Artista')),
        ('album',    'm3-album-symbolic',      _('Ordenar: Álbum')),
    ]
    def _on_mp3_sort_toggle(self, _btn):
        names = [m[0] for m in self._MP3_SORT_MODES]
        idx = (names.index(self._mp3_sort_mode) + 1) % len(self._MP3_SORT_MODES)
        mode, icon, label = self._MP3_SORT_MODES[idx]
        self._mp3_sort_mode = mode
        self._mp3_sort_btn.set_icon_name(icon)
        self._mp3_sort_btn.set_tooltip_text(label)
        self._mp3_list.invalidate_sort()
        toast = Adw.Toast(use_markup=False, title=label)
        toast.set_timeout(1)
        self._toast_overlay.add_toast(toast)
    def _mp3_sort_func(self, row1, row2):
        if not isinstance(row1, Mp3Row) or not isinstance(row2, Mp3Row):
            return 0
        mode = self._mp3_sort_mode
        if mode == 'title':
            k1 = (row1.tags.get('title') or Path(row1.path).stem).lower()
            k2 = (row2.tags.get('title') or Path(row2.path).stem).lower()
        elif mode == 'artist':
            k1 = (row1.tags.get('artist') or '').lower()
            k2 = (row2.tags.get('artist') or '').lower()
        elif mode == 'album':
            k1 = (row1.tags.get('album') or '').lower()
            k2 = (row2.tags.get('album') or '').lower()
        else:
            k1 = Path(row1.path).name.lower()
            k2 = Path(row2.path).name.lower()
        return -1 if k1 < k2 else (1 if k1 > k2 else 0)
