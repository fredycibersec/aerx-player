"""Podcasts: importar y exportar las suscripciones en OPML."""

import datetime
import os
import threading

from gi.repository import Gtk, Adw, Gio, GLib

from aerx.core import opml, podcasts
from aerx.storage import save_podcasts_data
from aerx.i18n import _, ngettext


class PodcastOpmlMixin:
    def _build_podcast_opml_button(self) -> Gtk.Widget:
        btn = Gtk.MenuButton()
        btn.set_icon_name('m3-more-vert-symbolic')
        btn.set_tooltip_text(_('Importar o exportar suscripciones'))
        btn.update_property([Gtk.AccessibleProperty.LABEL],
                            [_('Importar o exportar suscripciones (OPML)')])
        btn.add_css_class('flat')

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        popover = Gtk.Popover()
        for label, handler in ((_('Importar OPML…'), self._on_import_opml),
                               (_('Exportar OPML…'), self._on_export_opml)):
            item = Gtk.Button(label=label)
            item.add_css_class('flat')
            item.get_child().set_xalign(0)
            item.connect('clicked', lambda _b, h=handler: (popover.popdown(), h()))
            box.append(item)
        popover.set_child(box)
        btn.set_popover(popover)
        return btn

    @staticmethod
    def _opml_filters() -> Gio.ListStore:
        ff = Gtk.FileFilter()
        ff.set_name('OPML')
        ff.add_pattern('*.opml')
        ff.add_pattern('*.xml')
        ff.add_mime_type('text/x-opml')
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(ff)
        return filters

    # ── Exportar ─────────────────────────────────────────────────────────────

    def _on_export_opml(self):
        if not self._podcasts_data.get('subscriptions'):
            self._toast_overlay.add_toast(
                Adw.Toast(use_markup=False, title=_('No hay suscripciones para exportar')))
            return
        dialog = Gtk.FileDialog()
        dialog.set_title(_('Exportar suscripciones'))
        dialog.set_initial_name('podcasts_aerx.opml')
        dialog.set_filters(self._opml_filters())
        dialog.save(self, None, self._on_export_opml_finish)

    def _on_export_opml_finish(self, dialog, result):
        try:
            gfile = dialog.save_finish(result)
        except GLib.Error:
            return  # cancelado
        subs = list(self._podcasts_data.get('subscriptions', []))
        try:
            with open(gfile.get_path(), 'w', encoding='utf-8') as f:
                f.write(opml.build_opml(subs))
            msg = ngettext('{count} suscripción exportada', '{count} suscripciones exportadas',
                           len(subs)).format(count=len(subs))
        except (OSError, TypeError) as e:
            msg = _('Error al exportar: {error}').format(error=e)
        self._toast_overlay.add_toast(Adw.Toast(use_markup=False, title=msg))

    # ── Importar ─────────────────────────────────────────────────────────────

    def _on_import_opml(self):
        dialog = Gtk.FileDialog()
        dialog.set_title(_('Importar suscripciones'))
        dialog.set_filters(self._opml_filters())
        dialog.open(self, None, self._on_import_opml_finish)

    def _on_import_opml_finish(self, dialog, result):
        try:
            gfile = dialog.open_finish(result)
        except GLib.Error:
            return
        try:
            path = gfile.get_path()
            if os.path.getsize(path) > opml.MAX_OPML_BYTES:
                raise ValueError(_('el fichero es demasiado grande'))
            with open(path, 'rb') as f:
                feeds = opml.parse_opml(f.read())
        except (OSError, TypeError, ValueError) as e:
            self._toast_overlay.add_toast(Adw.Toast(use_markup=False, title=_('Error al importar: {error}').format(error=e)))
            return
        self._import_podcast_feeds(feeds)

    def _import_podcast_feeds(self, feeds: list[dict]) -> int:
        subs = self._podcasts_data.setdefault('subscriptions', [])
        now = datetime.datetime.now().isoformat()
        new = []
        for feed in feeds:
            if self._is_podcast_subscribed(feed['feed_url']):
                continue
            sub = {'feed_url': feed['feed_url'], 'name': feed['name'],
                   'artist': '', 'artwork_url': feed['artwork_url'],
                   'subscribed_at': now}
            subs.append(sub)
            new.append(sub)
        if not feeds:
            msg = _('El fichero no contiene podcasts')
        elif not new:
            msg = _('Ya sigues todos los podcasts del fichero')
        else:
            imported = len(new)
            skipped = len(feeds) - imported
            if skipped:
                msg = ngettext('{imported} podcast importado ({skipped} ya los seguías)',
                               '{imported} podcasts importados ({skipped} ya los seguías)',
                               imported).format(imported=imported, skipped=skipped)
            else:
                msg = ngettext('{imported} podcast importado', '{imported} podcasts importados',
                               imported).format(imported=imported)
        self._toast_overlay.add_toast(Adw.Toast(use_markup=False, title=msg))
        if new:
            self._save_podcasts_async()
            self._refresh_podcast_subscriptions()
            # El OPML solo trae nombre y feed: autor y carátula salen del
            # propio feed. De uno en uno, para no lanzar decenas de descargas.
            self._enrich_podcast_subs(new)
        return len(new)

    def _save_podcasts_async(self):
        data = self._podcasts_data
        threading.Thread(target=lambda: save_podcasts_data(data), daemon=True).start()

    def _enrich_podcast_subs(self, pending: list[dict]):
        if not pending:
            self._save_podcasts_async()
            self._refresh_podcast_subscriptions()
            return
        sub, rest = pending[0], pending[1:]

        def _done(result, _err):
            meta = result[0] if result else None
            GLib.idle_add(self._apply_podcast_meta, sub, meta, rest)

        podcasts.fetch_episodes(sub['feed_url'], _done, limit=0)

    def _apply_podcast_meta(self, sub: dict, meta, rest: list[dict]):
        if meta:
            sub['name'] = meta.get('name') or sub['name']
            sub['artist'] = meta.get('artist') or sub.get('artist', '')
            sub['artwork_url'] = sub.get('artwork_url') or meta.get('artwork_url', '')
        self._enrich_podcast_subs(rest)
        return GLib.SOURCE_REMOVE
