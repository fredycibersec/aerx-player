"""Vista «Reproduciendo», mini-reproductor y última sesión."""

import threading

from gi.repository import (
    Adw, Gtk, GLib, Pango,
)

from aerx.ui.rows import Mp3Row
from aerx.ui.visualizer import SpectrumVisualizer
from aerx.ui.common import a11y_label, _MINI_HALO_GEOMETRY, _MINI_WINDOW_SIZE, _NORMAL_MIN_SIZE
from aerx.storage import save_config
from aerx.i18n import _


class NowPlayingMixin:
    def _build_now_playing(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_start(24); box.set_margin_end(24)
        box.set_margin_top(12);   box.set_margin_bottom(24)
        box.set_hexpand(True)

        art_frame = Gtk.Frame()
        art_frame.set_halign(Gtk.Align.CENTER)
        art_frame.set_valign(Gtk.Align.CENTER)
        art_frame.add_css_class('card')

        self._cover_image = Gtk.Image()
        self._cover_image.set_pixel_size(160)
        self._cover_image.set_from_icon_name('m3-music-note-symbolic')
        self._cover_image.set_size_request(160, 160)
        self._cover_image.set_margin_start(8)
        self._cover_image.set_margin_end(8)
        self._cover_image.set_margin_top(8)
        self._cover_image.set_margin_bottom(8)
        art_frame.set_child(self._cover_image)

        # Anillo ambiental siempre visible alrededor de la carátula (radio
        # del hueco ~ mitad de los 176px del art_frame, con margen).
        self._cover_halo = SpectrumVisualizer(ring_geometry=(94, 24))
        art_wrap = Gtk.Overlay()
        art_wrap.set_child(self._cover_halo)
        art_wrap.add_overlay(art_frame)
        art_wrap.set_halign(Gtk.Align.CENTER)
        box.append(art_wrap)

        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

        self._title_label = Gtk.Label(label=_('Sin reproducir'))
        self._title_label.add_css_class('title-2')
        self._title_label.set_wrap(True)
        self._title_label.set_justify(Gtk.Justification.CENTER)
        self._title_label.set_max_width_chars(28)
        info_box.append(self._title_label)

        self._artist_label = Gtk.Label(label='')
        self._artist_label.add_css_class('body')
        self._artist_label.add_css_class('dim-label')
        self._artist_label.set_wrap(True)
        self._artist_label.set_justify(Gtk.Justification.CENTER)
        self._artist_label.set_max_width_chars(28)
        info_box.append(self._artist_label)

        self._album_label = Gtk.Label(label='')
        self._album_label.add_css_class('caption')
        self._album_label.add_css_class('dim-label')
        self._album_label.set_ellipsize(Pango.EllipsizeMode.END)
        self._album_label.set_max_width_chars(28)
        info_box.append(self._album_label)

        # Ancho acotado con Adw.Clamp y no con halign=CENTER: centrada, la
        # caja se medía al ancho completo (texto en una línea) pero recibía
        # su ancho natural, donde el texto ocupa dos; la última línea se
        # montaba sobre los datos de debajo («Bitrate»).
        info_clamp = Adw.Clamp(maximum_size=380, tightening_threshold=380)
        info_clamp.set_child(info_box)
        box.append(info_clamp)

        self._meta_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._meta_box.set_homogeneous(True)
        self._meta_box.set_hexpand(True)
        box.append(self._meta_box)

        self._spectrum_viz = SpectrumVisualizer(initial_mode='scope')
        box.append(self._spectrum_viz)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_child(box)
        scroll.set_hexpand(True)
        return scroll
    def _build_mini_player(self) -> Gtk.Widget:
        """Vista compacta: carátula con el anillo ambiental alrededor, fondo
        desenfocado (o sólido si no hay carátula apta), título/artista,
        barra de progreso (oculta en radio) y transporte
        (anterior/play-pause/siguiente). El botón de volver al
        modo completo vive solo en la cabecera (el mismo que abre el modo
        mini), no hace falta duplicarlo aquí."""
        overlay = Gtk.Overlay()

        self._mini_solid_bg = Gtk.Box()
        self._mini_solid_bg.add_css_class('mini-player-solid-bg')
        overlay.set_child(self._mini_solid_bg)

        self._mini_bg_picture = Gtk.Picture()
        self._mini_bg_picture.set_content_fit(Gtk.ContentFit.COVER)
        self._mini_bg_picture.set_can_shrink(True)
        self._mini_bg_picture.set_visible(False)
        overlay.add_overlay(self._mini_bg_picture)

        self._mini_dim_layer = Gtk.Box()
        self._mini_dim_layer.add_css_class('cover-dim-layer')
        self._mini_dim_layer.set_visible(False)
        overlay.add_overlay(self._mini_dim_layer)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        content.set_valign(Gtk.Align.CENTER)
        content.set_halign(Gtk.Align.CENTER)
        content.set_margin_top(24);    content.set_margin_bottom(24)
        content.set_margin_start(24);  content.set_margin_end(24)

        art_frame = Gtk.Frame()
        art_frame.set_halign(Gtk.Align.CENTER)
        art_frame.add_css_class('card')

        self._mini_cover_image = Gtk.Image()
        self._mini_cover_image.set_pixel_size(120)
        self._mini_cover_image.set_from_icon_name('m3-music-note-symbolic')
        self._mini_cover_image.set_size_request(120, 120)
        self._mini_cover_image.set_margin_start(6); self._mini_cover_image.set_margin_end(6)
        self._mini_cover_image.set_margin_top(6);   self._mini_cover_image.set_margin_bottom(6)
        art_frame.set_child(self._mini_cover_image)

        # Mismo anillo ambiental que rodea la carátula en la vista normal,
        # a escala del mini (sustituye al antiguo espectrograma de barras).
        self._mini_cover_halo = SpectrumVisualizer(ring_geometry=_MINI_HALO_GEOMETRY)
        art_frame.set_valign(Gtk.Align.CENTER)
        art_wrap = Gtk.Overlay()
        art_wrap.set_child(self._mini_cover_halo)
        art_wrap.add_overlay(art_frame)
        art_wrap.set_halign(Gtk.Align.CENTER)
        content.append(art_wrap)

        self._mini_title_label = Gtk.Label(label=_('Sin reproducir'))
        self._mini_title_label.add_css_class('title-2')
        self._mini_title_label.set_wrap(True)
        self._mini_title_label.set_justify(Gtk.Justification.CENTER)
        self._mini_title_label.set_max_width_chars(24)
        content.append(self._mini_title_label)

        self._mini_artist_label = Gtk.Label(label='')
        self._mini_artist_label.add_css_class('body')
        self._mini_artist_label.add_css_class('dim-label')
        self._mini_artist_label.set_wrap(True)
        self._mini_artist_label.set_justify(Gtk.Justification.CENTER)
        self._mini_artist_label.set_max_width_chars(24)
        content.append(self._mini_artist_label)

        transport = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        transport.set_halign(Gtk.Align.CENTER)

        self._mini_prev_btn = Gtk.Button()
        self._mini_prev_btn.set_icon_name('m3-skip-previous-symbolic')
        self._mini_prev_btn.add_css_class('circular')
        self._mini_prev_btn.set_tooltip_text(_('Anterior'))
        self._mini_prev_btn.connect('clicked', self._on_prev_track)
        transport.append(self._mini_prev_btn)

        self._mini_play_btn = Gtk.Button()
        self._mini_play_btn.set_icon_name('m3-play-arrow-symbolic')
        self._mini_play_btn.add_css_class('circular')
        self._mini_play_btn.add_css_class('suggested-action')
        self._mini_play_btn.add_css_class('m3-fab')
        self._mini_play_btn.set_size_request(56, 56)
        self._mini_play_btn.set_tooltip_text(_('Reproducir'))
        self._mini_play_btn.connect('clicked', self._on_play_pause)
        transport.append(self._mini_play_btn)

        self._mini_next_btn = Gtk.Button()
        self._mini_next_btn.set_icon_name('m3-skip-next-symbolic')
        self._mini_next_btn.add_css_class('circular')
        self._mini_next_btn.set_tooltip_text(_('Siguiente'))
        self._mini_next_btn.connect('clicked', self._on_next_track)
        transport.append(self._mini_next_btn)

        content.append(transport)

        # Progreso de la canción, sincronizado con la barra de la vista
        # normal (_update_position actualiza las dos). Oculta en radio.
        self._mini_progress_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._mini_progress_box.set_size_request(252, -1)
        self._mini_progress_box.set_halign(Gtk.Align.CENTER)

        self._mini_pos_label = Gtk.Label(label='0:00')
        self._mini_pos_label.add_css_class('caption')
        self._mini_pos_label.add_css_class('numeric')
        self._mini_progress_box.append(self._mini_pos_label)

        self._mini_seek_bar = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 1, 0.01)
        self._mini_seek_bar.set_hexpand(True)
        self._mini_seek_bar.set_draw_value(False)
        self._mini_seek_bar.add_css_class('m3-wavy')
        a11y_label(self._mini_seek_bar, _('Posición de reproducción'))
        self._mini_seek_bar.connect('change-value', self._on_seek)
        self._mini_progress_box.append(self._mini_seek_bar)

        self._mini_dur_label = Gtk.Label(label='0:00')
        self._mini_dur_label.add_css_class('caption')
        self._mini_dur_label.add_css_class('numeric')
        self._mini_progress_box.append(self._mini_dur_label)

        content.append(self._mini_progress_box)

        overlay.add_overlay(content)
        return overlay
    def _on_toggle_mini_clicked(self, _btn):
        self._set_mini_mode(not self._mini_mode)
        self._config['mini_mode'] = self._mini_mode
        threading.Thread(target=lambda: save_config(self._config), daemon=True).start()
    # ── Recordar la última sesión ────────────────────────────────────────────

    def _remember_session(self, session: dict):
        if self._config.get('last_session') == session:
            return
        self._config['last_session'] = session
        threading.Thread(target=lambda: save_config(self._config), daemon=True).start()
    def _restore_last_session(self):
        """Deja preparada (sin reproducir) la última emisora o pista y vuelve
        al modo mini si se cerró en él. Va después de cargar las listas."""
        session = self._config.get('last_session')
        if isinstance(session, dict):
            if session.get('kind') == 'radio':
                row = self._station_rows.get(session.get('url', ''))
                if row is not None:
                    self._on_station_activated(self._radio_list, row, autoplay=False)
            elif session.get('kind') == 'file':
                i = 0
                while (row := self._mp3_list.get_row_at_index(i)) is not None:
                    if isinstance(row, Mp3Row) and row.path == session.get('path'):
                        self._on_mp3_activated(self._mp3_list, row, autoplay=False)
                        break
                    i += 1
        if self._config.get('mini_mode'):
            self._set_mini_mode(True)
        return GLib.SOURCE_REMOVE
    def _set_mini_mode(self, enabled: bool):
        if enabled == self._mini_mode:
            return
        self._mini_mode = enabled

        if enabled:
            w, h = self.get_width(), self.get_height()
            self._normal_win_size = (w, h) if w > 0 and h > 0 else self.get_default_size()
            self._mode_stack.set_visible_child_name('mini')
            self._header_search.set_visible(False)
            if self._sidebar_btn:
                self._sidebar_btn.set_visible(False)
            self._mini_btn.set_icon_name('m3-open-in-full-symbolic')
            self._mini_btn.set_tooltip_text(_('Volver al modo completo'))
            self._refresh_cover_backgrounds()
            # El mínimo normal (480x500) impediría encoger la ventana por
            # debajo de eso, así que hay que bajarlo también al tamaño mini.
            self.set_size_request(*_MINI_WINDOW_SIZE)
            self.set_default_size(*_MINI_WINDOW_SIZE)
            self.set_resizable(False)
        else:
            self.set_resizable(True)
            self.set_size_request(*_NORMAL_MIN_SIZE)
            self._mode_stack.set_visible_child_name('normal')
            self._header_search.set_visible(True)
            if self._sidebar_btn:
                self._sidebar_btn.set_visible(True)
            self._mini_btn.set_icon_name('m3-picture-in-picture-symbolic')
            self._mini_btn.set_tooltip_text(_('Modo mini'))
            if self._normal_win_size:
                self.set_default_size(*self._normal_win_size)
    # ── UI helpers ─────────────────────────────────────────────────────────────

    def _set_radio_mode(self, is_radio: bool):
        self._live_box.set_visible(is_radio)
        self._history_btn.set_visible(is_radio)
        self._record_btn.set_visible(is_radio)
        if not is_radio:
            self._stop_recording()
        self._update_transport_mode()
        self._progress_box.set_visible(not is_radio)
        self._mini_progress_box.set_visible(not is_radio)
    def _update_meta_chips(self, chips: dict):
        while child := self._meta_box.get_first_child():
            self._meta_box.remove(child)
        valid = [(k, v) for k, v in chips.items() if v]
        for i, (key, val) in enumerate(valid):
            chip = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            chip.set_margin_start(4)
            chip.set_margin_end(4)
            if len(valid) == 1:
                chip.set_halign(Gtk.Align.CENTER)
            else:
                chip.set_halign(Gtk.Align.END if i == 0 else Gtk.Align.START)
            # La clave llega ya traducida; los dos puntos van con ella porque
            # hay idiomas que los separan con un espacio.
            k = Gtk.Label(label=_('{label}:').format(label=key))
            k.add_css_class('caption')
            k.add_css_class('dim-label')
            chip.append(k)
            v = Gtk.Label(label=str(val))
            v.add_css_class('caption')
            v.set_ellipsize(Pango.EllipsizeMode.END)
            v.set_max_width_chars(18)
            chip.append(v)
            self._meta_box.append(chip)
