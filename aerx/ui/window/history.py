"""Historial de canciones de la radio: botón con desplegable en la barra de
controles (solo en modo radio) y guardado en history.json."""

import datetime
import threading

from gi.repository import Gtk, Gdk, GLib, Adw

from aerx.core.history import SongHistory
from aerx.storage import save_history
from aerx.i18n import _


class HistoryMixin:
    HISTORY_SAVE_DELAY_MS = 2000

    def _build_history_button(self) -> Gtk.Widget:
        self._history_btn = Gtk.MenuButton()
        self._history_btn.set_icon_name('m3-history-symbolic')
        self._history_btn.set_tooltip_text(_('Canciones escuchadas'))
        self._history_btn.add_css_class('flat')
        self._history_btn.set_visible(False)

        pop = Gtk.Popover()
        pop.connect('show', lambda _p: self._refresh_history_list())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_start(8); box.set_margin_end(8)
        box.set_margin_top(8);   box.set_margin_bottom(8)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label=_('Canciones escuchadas'), xalign=0)
        title.add_css_class('heading')
        title.set_hexpand(True)
        header.append(title)
        self._history_clear_btn = Gtk.Button()
        self._history_clear_btn.set_icon_name('m3-delete-symbolic')
        self._history_clear_btn.set_tooltip_text(_('Borrar el historial'))
        self._history_clear_btn.add_css_class('flat')
        self._history_clear_btn.connect('clicked', self._on_history_clear)
        header.append(self._history_clear_btn)
        box.append(header)

        self._history_stack = Gtk.Stack()
        empty = Gtk.Label(label=_('Aún no hay canciones.\nAparecerán aquí las que '
                                  'anuncien las emisoras.'))
        empty.set_justify(Gtk.Justification.CENTER)
        empty.add_css_class('dim-label')
        empty.set_margin_top(24); empty.set_margin_bottom(24)
        self._history_stack.add_named(empty, 'empty')

        self._history_list = Gtk.ListBox()
        self._history_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self._history_list.add_css_class('boxed-list')
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_height(True)
        scroll.set_max_content_height(380)
        scroll.set_min_content_width(340)
        scroll.set_child(self._history_list)
        self._history_stack.add_named(scroll, 'list')
        box.append(self._history_stack)

        pop.set_child(box)
        self._history_btn.set_popover(pop)
        return self._history_btn

    def _record_song(self, title: str, artist: str):
        station = (self._current_station or {}).get('name', '')
        if self._song_history.add(title, artist, station):
            self._schedule_history_save()

    def _schedule_history_save(self):
        if self._history_save_timer:
            GLib.source_remove(self._history_save_timer)
        self._history_save_timer = GLib.timeout_add(
            self.HISTORY_SAVE_DELAY_MS, self._save_history_now)

    def _save_history_now(self, sync: bool = False):
        self._history_save_timer = None
        entries = self._song_history.to_list()
        if sync:
            save_history(entries)
        else:
            threading.Thread(target=save_history, args=(entries,), daemon=True).start()
        return GLib.SOURCE_REMOVE

    def _flush_history_save(self):
        if self._history_save_timer:
            GLib.source_remove(self._history_save_timer)
            self._save_history_now(sync=True)

    def _refresh_history_list(self):
        while row := self._history_list.get_first_child():
            self._history_list.remove(row)
        entries = self._song_history.entries
        self._history_stack.set_visible_child_name('list' if entries else 'empty')
        self._history_clear_btn.set_sensitive(bool(entries))
        today = datetime.date.today()
        for entry in entries:
            self._history_list.append(self._make_history_row(entry, today))

    def _make_history_row(self, entry: dict, today: datetime.date) -> Gtk.Widget:
        row = Adw.ActionRow()
        row.set_title(GLib.markup_escape_text(entry['title']))
        when = datetime.datetime.fromtimestamp(entry['time']) if entry['time'] else None
        if when is None:
            stamp = ''
        elif when.date() == today:
            stamp = when.strftime(_('%H:%M'))
        else:
            stamp = when.strftime(_('%d/%m %H:%M'))
        sub = ' · '.join(p for p in (entry['artist'], entry['station'], stamp) if p)
        row.set_subtitle(GLib.markup_escape_text(sub))
        row.set_title_lines(2)
        row.set_subtitle_lines(2)
        # Las filas se leen enteras con lector de pantalla.
        row.update_property([Gtk.AccessibleProperty.LABEL],
                            [f"{SongHistory.as_text(entry)}. {sub}"])
        copy_btn = Gtk.Button()
        copy_btn.set_icon_name('m3-content-copy-symbolic')
        copy_btn.set_tooltip_text(_('Copiar «artista - canción»'))
        copy_btn.update_property([Gtk.AccessibleProperty.LABEL],
                                 [_('Copiar {song}').format(song=SongHistory.as_text(entry))])
        copy_btn.add_css_class('flat')
        copy_btn.set_valign(Gtk.Align.CENTER)
        copy_btn.connect('clicked', lambda _b: self._copy_history_entry(entry))
        row.add_suffix(copy_btn)
        return row

    def _copy_history_entry(self, entry: dict):
        text = SongHistory.as_text(entry)
        Gdk.Display.get_default().get_clipboard().set(text)
        self._toast_overlay.add_toast(Adw.Toast(use_markup=False, title=_('Copiado: {song}').format(song=text), timeout=2))

    def _on_history_clear(self, _btn):
        backup = self._song_history.to_list()
        self._song_history.clear()
        self._refresh_history_list()
        self._schedule_history_save()
        toast = Adw.Toast(use_markup=False, title=_('Historial borrado'), timeout=5)
        toast.set_button_label(_('Deshacer'))
        toast.connect('button-clicked', lambda _t: self._undo_history_clear(backup))
        self._toast_overlay.add_toast(toast)

    def _undo_history_clear(self, backup: list):
        self._song_history = SongHistory(backup)
        self._refresh_history_list()
        self._schedule_history_save()
