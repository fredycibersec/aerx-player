"""Podcasts: búsqueda, suscripciones, episodios, descargas y progreso."""

import datetime
import threading
import urllib.parse
from pathlib import Path

from gi.repository import (
    Gtk, Adw, Gst, GLib, Pango,
)

from aerx.ui.rows import EpisodeRow
from aerx.paths import PODCAST_DOWNLOAD_DIR
from aerx.ui.common import a11y_label, _pixbuf_from_bytes
from aerx.storage import episode_download_path, save_podcasts_data
from aerx.formatting import fmt_pub_date
from aerx.core import podcasts, radio_browser
from aerx.i18n import _


class PodcastPageMixin:
    # ── Podcasts ─────────────────────────────────────────────────────────────

    def _build_podcasts_page(self) -> Gtk.Widget:
        """Drill-down propio de 2 niveles dentro de la sección: 'shows'
        (buscar/suscripciones) ↔ 'episodes' (lista de un show abierto),
        sin tocar el back-arrow del rail exterior (ese siempre vuelve al
        menú principal; el de aquí vuelve de episodios a shows)."""
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        self._podcast_stack = Gtk.Stack()
        self._podcast_stack.set_vexpand(True)

        # ── página "shows": buscador + suscripciones/resultados ──
        shows_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        search_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        search_bar.set_margin_start(8); search_bar.set_margin_end(8)
        search_bar.set_margin_top(8);   search_bar.set_margin_bottom(4)
        self._podcast_search = Gtk.SearchEntry()
        self._podcast_search.set_placeholder_text(_('Buscar podcasts…'))
        a11y_label(self._podcast_search, _('Buscar podcasts'))
        self._podcast_search.set_hexpand(True)
        self._podcast_search.connect('activate', self._on_podcast_search)
        self._podcast_search.connect('search-changed', self._on_podcast_search_changed)
        search_bar.append(self._podcast_search)
        search_bar.append(self._build_podcast_opml_button())
        shows_page.append(search_bar)

        self._podcast_shows_stack = Gtk.Stack()
        self._podcast_shows_stack.set_vexpand(True)

        sub_scroll = Gtk.ScrolledWindow()
        sub_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sub_scroll.set_vexpand(True)
        self._podcast_sub_list = Gtk.ListBox()
        self._podcast_sub_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._podcast_sub_list.add_css_class('boxed-list')
        self._podcast_sub_list.set_margin_start(8)
        self._podcast_sub_list.set_margin_end(8)
        self._podcast_sub_list.set_margin_bottom(8)
        self._podcast_sub_list.connect('row-activated', self._on_podcast_show_row_activated)
        sub_scroll.set_child(self._podcast_sub_list)
        self._podcast_shows_stack.add_named(sub_scroll, 'subscriptions')

        res_scroll = Gtk.ScrolledWindow()
        res_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        res_scroll.set_vexpand(True)
        self._podcast_results_list = Gtk.ListBox()
        self._podcast_results_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._podcast_results_list.add_css_class('boxed-list')
        self._podcast_results_list.set_margin_start(8)
        self._podcast_results_list.set_margin_end(8)
        self._podcast_results_list.set_margin_bottom(8)
        self._podcast_results_list.connect('row-activated', self._on_podcast_show_row_activated)
        res_scroll.set_child(self._podcast_results_list)
        self._podcast_shows_stack.add_named(res_scroll, 'results')

        shows_page.append(self._podcast_shows_stack)
        self._podcast_stack.add_named(shows_page, 'shows')

        # ── página "episodes": atrás + título + lista de episodios ──
        episodes_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        ep_back_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ep_back_row.set_margin_start(4); ep_back_row.set_margin_end(12)
        ep_back_row.set_margin_top(8);   ep_back_row.set_margin_bottom(4)
        ep_back_btn = Gtk.Button()
        ep_back_btn.set_icon_name('m3-arrow-back-symbolic')
        ep_back_btn.set_tooltip_text(_('Volver a Podcasts'))
        ep_back_btn.add_css_class('flat')
        ep_back_btn.add_css_class('circular')
        ep_back_btn.connect('clicked', self._on_podcast_shows_back)
        ep_back_row.append(ep_back_btn)
        self._podcast_show_title_label = Gtk.Label()
        self._podcast_show_title_label.add_css_class('heading')
        self._podcast_show_title_label.set_xalign(0)
        self._podcast_show_title_label.set_ellipsize(Pango.EllipsizeMode.END)
        ep_back_row.append(self._podcast_show_title_label)
        episodes_page.append(ep_back_row)

        ep_scroll = Gtk.ScrolledWindow()
        ep_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        ep_scroll.set_vexpand(True)
        self._podcast_episode_list = Gtk.ListBox()
        self._podcast_episode_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._podcast_episode_list.add_css_class('boxed-list')
        self._podcast_episode_list.set_margin_start(8)
        self._podcast_episode_list.set_margin_end(8)
        self._podcast_episode_list.set_margin_bottom(8)
        self._podcast_episode_list.connect('row-activated', self._on_episode_activated)
        ep_scroll.set_child(self._podcast_episode_list)
        episodes_page.append(ep_scroll)

        self._podcast_stack.add_named(episodes_page, 'episodes')

        outer.append(self._podcast_stack)
        self._refresh_podcast_subscriptions()
        return outer
    def _set_generic_logo(self, img: Gtk.Image, data: bytes):
        if not data:
            return
        pb = _pixbuf_from_bytes(data, 40)
        if pb:
            GLib.idle_add(img.set_from_pixbuf, pb)
    def _build_podcast_show_row(self, show: dict, subscribed: bool) -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow()
        row.show_meta = show
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.set_margin_start(8); box.set_margin_end(8)
        box.set_margin_top(6);   box.set_margin_bottom(6)
        row.set_child(box)

        logo = Gtk.Image()
        logo.set_pixel_size(40)
        logo.set_size_request(40, 40)
        logo.set_from_icon_name('m3-podcasts-symbolic')
        box.append(logo)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_hexpand(True)
        vbox.set_overflow(Gtk.Overflow.HIDDEN)
        box.append(vbox)

        name_label = Gtk.Label(label=show.get('name', ''))
        name_label.set_xalign(0)
        name_label.add_css_class('body')
        name_label.set_ellipsize(Pango.EllipsizeMode.END)
        vbox.append(name_label)

        artist_label = Gtk.Label(label=show.get('artist', ''))
        artist_label.set_xalign(0)
        artist_label.add_css_class('caption')
        artist_label.add_css_class('dim-label')
        artist_label.set_ellipsize(Pango.EllipsizeMode.END)
        vbox.append(artist_label)

        sub_btn = Gtk.Button()
        sub_btn.set_icon_name('m3-star-symbolic' if subscribed else 'm3-star-outline-symbolic')
        sub_btn.set_tooltip_text(_('Cancelar suscripción') if subscribed else _('Suscribirse'))
        sub_btn.add_css_class('flat')
        sub_btn.add_css_class('circular')
        sub_btn.set_valign(Gtk.Align.CENTER)
        sub_btn.connect('clicked', lambda b, s=show: self._on_podcast_subscribe_toggle(s, b))
        box.append(sub_btn)

        artwork = show.get('artwork_url', '')
        if artwork and artwork.startswith('http'):
            radio_browser.fetch_image(
                artwork, lambda data, err, im=logo: self._set_generic_logo(im, data))

        return row
    def _refresh_podcast_subscriptions(self):
        if self._podcast_sub_list is None:
            return
        while child := self._podcast_sub_list.get_first_child():
            self._podcast_sub_list.remove(child)
        subs = self._podcasts_data.get('subscriptions', [])
        if not subs:
            placeholder = Gtk.ListBoxRow()
            placeholder.set_selectable(False)
            placeholder.set_activatable(False)
            lbl = Gtk.Label(label=_('Aún no sigues ningún podcast. Búscalos arriba.'))
            lbl.add_css_class('dim-label')
            lbl.set_wrap(True)
            lbl.set_margin_top(24); lbl.set_margin_bottom(24)
            lbl.set_margin_start(12); lbl.set_margin_end(12)
            placeholder.set_child(lbl)
            a11y_label(placeholder, lbl.get_label())
            self._podcast_sub_list.append(placeholder)
            return
        for sub in subs:
            self._podcast_sub_list.append(self._build_podcast_show_row(sub, subscribed=True))
    def _is_podcast_subscribed(self, feed_url: str) -> bool:
        return any(s.get('feed_url') == feed_url
                   for s in self._podcasts_data.get('subscriptions', []))
    def _on_podcast_subscribe_toggle(self, show: dict, btn: Gtk.Button):
        feed_url = show.get('feed_url', '')
        subs = self._podcasts_data.setdefault('subscriptions', [])
        if self._is_podcast_subscribed(feed_url):
            self._podcasts_data['subscriptions'] = [
                s for s in subs if s.get('feed_url') != feed_url]
            btn.set_icon_name('m3-star-outline-symbolic')
            btn.set_tooltip_text(_('Suscribirse'))
        else:
            subs.append({
                'feed_url':      feed_url,
                'name':          show.get('name', ''),
                'artist':        show.get('artist', ''),
                'artwork_url':   show.get('artwork_url', ''),
                'subscribed_at': datetime.datetime.now().isoformat(),
            })
            btn.set_icon_name('m3-star-symbolic')
            btn.set_tooltip_text(_('Cancelar suscripción'))
        threading.Thread(target=lambda: save_podcasts_data(self._podcasts_data), daemon=True).start()
        self._refresh_podcast_subscriptions()
    def _on_podcast_search_changed(self, entry):
        if not entry.get_text().strip():
            self._podcast_shows_stack.set_visible_child_name('subscriptions')
    def _on_podcast_search(self, entry):
        query = entry.get_text().strip()
        if not query:
            self._podcast_shows_stack.set_visible_child_name('subscriptions')
            return
        while child := self._podcast_results_list.get_first_child():
            self._podcast_results_list.remove(child)
        self._podcast_shows_stack.set_visible_child_name('results')
        podcasts.search_shows(query, self._on_podcast_search_result)
    def _on_podcast_search_result(self, shows, err):
        def _apply():
            while child := self._podcast_results_list.get_first_child():
                self._podcast_results_list.remove(child)
            if err or not shows:
                placeholder = Gtk.ListBoxRow()
                placeholder.set_selectable(False)
                placeholder.set_activatable(False)
                lbl = Gtk.Label(
                    label=(_('Error al buscar: {error}').format(error=err) if err
                           else _('Sin resultados.')))
                lbl.add_css_class('dim-label')
                lbl.set_wrap(True)
                lbl.set_margin_top(24); lbl.set_margin_bottom(24)
                lbl.set_margin_start(12); lbl.set_margin_end(12)
                placeholder.set_child(lbl)
                a11y_label(placeholder, lbl.get_label())
                self._podcast_results_list.append(placeholder)
                return
            for show in shows:
                subscribed = self._is_podcast_subscribed(show['feed_url'])
                self._podcast_results_list.append(
                    self._build_podcast_show_row(show, subscribed=subscribed))
        GLib.idle_add(_apply)
    def _on_podcast_show_row_activated(self, _listbox, row):
        show = getattr(row, 'show_meta', None)
        if show:
            self._open_podcast_show(show)
    def _open_podcast_show(self, show: dict):
        self._current_podcast_show = show
        self._podcast_show_title_label.set_label(show.get('name', ''))
        while child := self._podcast_episode_list.get_first_child():
            self._podcast_episode_list.remove(child)
        loading = Gtk.ListBoxRow()
        loading.set_selectable(False)
        loading.set_activatable(False)
        lbl = Gtk.Label(label=_('Cargando episodios…'))
        lbl.add_css_class('dim-label')
        lbl.set_margin_top(24); lbl.set_margin_bottom(24)
        loading.set_child(lbl)
        self._podcast_episode_list.append(loading)
        self._podcast_stack.set_visible_child_name('episodes')
        podcasts.fetch_episodes(show['feed_url'], self._on_podcast_episodes_fetched)
    def _on_podcast_episodes_fetched(self, result, err):
        show_meta, episodes = result if result else (None, None)

        def _apply():
            while child := self._podcast_episode_list.get_first_child():
                self._podcast_episode_list.remove(child)
            if err or not episodes:
                placeholder = Gtk.ListBoxRow()
                placeholder.set_selectable(False)
                placeholder.set_activatable(False)
                lbl = Gtk.Label(
                    label=(_('No se pudieron cargar los episodios.') if err
                           else _('Sin episodios.')))
                lbl.add_css_class('dim-label')
                lbl.set_margin_top(24); lbl.set_margin_bottom(24)
                placeholder.set_child(lbl)
                a11y_label(placeholder, lbl.get_label())
                self._podcast_episode_list.append(placeholder)
                return
            for ep in episodes:
                state = self._podcasts_data.get('episodes', {}).get(ep['guid'], {})
                row = EpisodeRow(ep, state,
                                  on_download=self._on_episode_download_clicked,
                                  on_remove_download=self._on_episode_remove_download_clicked)
                artwork = ep.get('artwork_url', '')
                if artwork and artwork.startswith('http'):
                    radio_browser.fetch_image(
                        artwork,
                        lambda data, e, r=row: r.set_logo_bytes(data) if data else None,
                    )
                self._podcast_episode_list.append(row)
        GLib.idle_add(_apply)
    def _on_podcast_shows_back(self, _btn):
        self._podcast_stack.set_visible_child_name('shows')
    def _on_episode_download_clicked(self, row: 'EpisodeRow'):
        ep = row.episode
        dest = episode_download_path(ep['guid'], ep['audio_url'])
        PODCAST_DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
        row.set_download_state('downloading')

        def _progress(done, total):
            if total:
                pct = int(done * 100 / total)
                GLib.idle_add(row.set_tooltip_text,
                              _('Descargando… {percent}%').format(percent=pct))

        def _done(path, err):
            def _apply():
                if err or not path:
                    row.set_download_state('none')
                    self._toast_overlay.add_toast(
                        Adw.Toast(use_markup=False, title=_('No se pudo descargar: {error}').format(
                            error=err or _('error desconocido'))))
                    return
                entry = self._podcasts_data.setdefault('episodes', {}).setdefault(ep['guid'], {})
                entry.update({
                    'feed_url':       (self._current_podcast_show or {}).get('feed_url', ''),
                    'title':          ep.get('title', ''),
                    'pub_date':       ep.get('pub_date', ''),
                    'audio_url':      ep.get('audio_url', ''),
                    'duration_sec':   ep.get('duration_sec', 0),
                    'downloaded_path': str(path),
                })
                entry.setdefault('listened', False)
                entry.setdefault('position_sec', 0)
                threading.Thread(target=lambda: save_podcasts_data(self._podcasts_data), daemon=True).start()
                row.set_download_state('done')
            GLib.idle_add(_apply)

        podcasts.download_episode(ep['audio_url'], str(dest), _done, progress_cb=_progress)
    def _on_episode_remove_download_clicked(self, row: 'EpisodeRow'):
        ep = row.episode
        entry = self._podcasts_data.get('episodes', {}).get(ep['guid'])
        if entry and entry.get('downloaded_path'):
            Path(entry['downloaded_path']).unlink(missing_ok=True)
            entry['downloaded_path'] = None
            threading.Thread(target=lambda: save_podcasts_data(self._podcasts_data), daemon=True).start()
        row.set_download_state('none')
    def _on_episode_activated(self, _listbox, row):
        if not isinstance(row, EpisodeRow):
            return
        ep = row.episode
        show = self._current_podcast_show or {}
        state = self._podcasts_data.get('episodes', {}).get(ep['guid'], {})

        self._current_track_index = -1
        self._is_radio        = False
        self._radio_live      = False
        self._current_station = None
        self._current_file    = None
        self._current_episode = {**ep, 'show_name': show.get('name', ''), 'row': row}
        self._pending_uri     = None

        self._title_label.set_text(ep.get('title', ''))
        self._artist_label.set_text(show.get('name', ''))
        self._album_label.set_text(fmt_pub_date(ep.get('pub_date', '')))
        self._set_radio_mode(False)

        self._current_cover_data = None
        self._apply_cover_pixbuf(None, 'm3-podcasts-symbolic')
        artwork = ep.get('artwork_url') or show.get('artwork_url', '')
        if artwork and artwork.startswith('http'):
            radio_browser.fetch_image(artwork, self._on_episode_cover_fetched)

        downloaded = state.get('downloaded_path')
        if downloaded and Path(downloaded).exists():
            uri = 'file://' + urllib.parse.quote(downloaded)
        else:
            uri = ep['audio_url']
        self._player.play(uri, rate=self._podcast_rate)

        resume_at = state.get('position_sec', 0)
        if resume_at and resume_at > 2 and not state.get('listened'):
            GLib.timeout_add(800, self._seek_resume_once, int(resume_at * Gst.SECOND))

        self._update_meta_chips({_('Podcast'): show.get('name', '')})
    def _seek_resume_once(self, pos_ns):
        self._player.seek(pos_ns)
        return False
    def _on_episode_cover_fetched(self, data, err):
        if not data:
            return
        pb = _pixbuf_from_bytes(data, 160)
        if not pb:
            return
        def _apply():
            self._current_cover_data = data
            self._apply_cover_pixbuf(pb, 'm3-podcasts-symbolic')
        GLib.idle_add(_apply)
    def _maybe_save_episode_progress(self, pos_sec: int, dur_sec: int):
        """Persiste la posición del episodio actual, con throttling (no en
        cada tick de 500ms del timer, solo cada ~5s de progreso real)."""
        ep = self._current_episode
        if ep is None:
            return
        last = ep.get('_last_saved_pos', -999)
        if abs(pos_sec - last) < 5:
            return
        ep['_last_saved_pos'] = pos_sec
        entry = self._podcasts_data.setdefault('episodes', {}).setdefault(ep['guid'], {})
        entry.update({
            'feed_url':    (self._current_podcast_show or {}).get('feed_url', ''),
            'title':       ep.get('title', ''),
            'pub_date':    ep.get('pub_date', ''),
            'audio_url':   ep.get('audio_url', ''),
            'duration_sec': dur_sec or ep.get('duration_sec', 0),
            'position_sec': pos_sec,
        })
        entry.setdefault('listened', False)
        entry.setdefault('downloaded_path', None)
        threading.Thread(target=lambda: save_podcasts_data(self._podcasts_data), daemon=True).start()
    def _mark_current_episode_listened(self):
        ep = self._current_episode
        if ep is None:
            return
        entry = self._podcasts_data.setdefault('episodes', {}).setdefault(ep['guid'], {})
        entry.update({
            'feed_url':    (self._current_podcast_show or {}).get('feed_url', ''),
            'title':       ep.get('title', ''),
            'pub_date':    ep.get('pub_date', ''),
            'audio_url':   ep.get('audio_url', ''),
            'listened':    True,
            'position_sec': 0,
        })
        entry.setdefault('downloaded_path', None)
        entry.setdefault('duration_sec', ep.get('duration_sec', 0))
        threading.Thread(target=lambda: save_podcasts_data(self._podcasts_data), daemon=True).start()
        row = ep.get('row')
        if row is not None:
            row.set_listened(True)
