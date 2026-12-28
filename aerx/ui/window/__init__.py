"""Ventana principal de ÆRx Player, compuesta por mixins."""

from pathlib import Path

from gi.repository import Gtk, Adw, GLib

from aerx.ui.window.cover import CoverMixin
from aerx.ui.window.theme import ThemeMixin
from aerx.ui.window.layout import LayoutMixin
from aerx.ui.window.home import HomeMixin
from aerx.ui.window.favorites import FavoritesMixin
from aerx.ui.window.podcast_page import PodcastPageMixin
from aerx.ui.window.podcast_opml import PodcastOpmlMixin
from aerx.ui.window.explore import ExploreMixin
from aerx.ui.window.radio_page import RadioPageMixin
from aerx.ui.window.local import LocalMusicMixin
from aerx.ui.window.tag_editor import TagEditorMixin
from aerx.ui.window.nowplaying import NowPlayingMixin
from aerx.ui.window.controls import ControlsMixin
from aerx.ui.window.playback import PlaybackMixin
from aerx.ui.window.desktop import DesktopMixin
from aerx.ui.window.settings import SettingsMixin
from aerx.ui.window.history import HistoryMixin
from aerx.ui.window.speed import PODCAST_RATES, PodcastSpeedMixin
from aerx.ui.window.recording import RecordingMixin
from aerx.ui.window.updater import UpdaterMixin
from aerx.ui.window.equalizer import EqualizerMixin
from aerx.ui.window.shortcuts import ShortcutsMixin

from aerx.ui.rows import GenreHeaderRow, StationRow
from aerx.core.player import Player
from aerx.ui.common import _NORMAL_MIN_SIZE
from aerx.storage import load_config, load_history, load_podcasts_data
from aerx.core.history import SongHistory
from aerx.desktop import mpris


class RadioWindow(
        CoverMixin,
        ThemeMixin,
        LayoutMixin,
        HomeMixin,
        FavoritesMixin,
        PodcastPageMixin,
        PodcastOpmlMixin,
        ExploreMixin,
        RadioPageMixin,
        LocalMusicMixin,
        TagEditorMixin,
        NowPlayingMixin,
        ControlsMixin,
        PlaybackMixin,
        DesktopMixin,
        SettingsMixin,
        HistoryMixin,
        PodcastSpeedMixin,
        RecordingMixin,
        UpdaterMixin,
        EqualizerMixin,
        ShortcutsMixin,
        Adw.ApplicationWindow):
    """Ventana principal. Cada mixin aporta una parte (página, reproducción,
    integración con el escritorio…); todos comparten el estado de `self`,
    que se inicializa aquí."""

    def __init__(self, app):
        super().__init__(application=app)
        self.set_title('ÆRx Player')
        self.set_default_size(960, 640)
        self.set_size_request(*_NORMAL_MIN_SIZE)

        self._player = Player()
        self._player.connect('metadata-changed', self._on_metadata)
        self._player.connect('cover-data',       self._on_cover_data)
        self._player.connect('state-changed',    self._on_state_changed)
        self._player.connect('error',            self._on_player_error)
        self._player.connect('spectrum',         self._on_spectrum)
        self._player.connect('eos',              self._on_eos)

        self._current_station     = None
        # Radio: True mientras el usuario quiere escuchar la emisión (aunque
        # GStreamer esté un momento en PAUSED por buffering). En radio no hay
        # pausa: el botón detiene y vuelve a conectar al directo.
        self._radio_live          = False
        # Reconexión automática si el stream se corta (red, servidor…).
        self._radio_retry         = 0
        self._radio_retry_id      = None
        self._radio_playing_since = None
        self._current_file        = None
        self._current_episode     = None
        self._podcasts_data       = load_podcasts_data()
        self._current_podcast_show = None
        self._podcast_search      = None
        self._podcast_shows_stack = None
        self._podcast_sub_list    = None
        self._podcast_results_list = None
        self._podcast_episode_list = None
        self._podcast_show_title_label = None
        self._podcast_progress_save_timer = None
        self._station_rows: dict[str, StationRow] = {}
        self._position_timer      = None
        self._is_radio            = True
        self._current_track_index = -1
        self._known_paths: set[str] = set()
        self._cache_save_timer    = None
        self._current_mp3_row     = None
        self._split_view          = None
        self._sidebar_btn         = None
        self._mode_btn            = None
        self._genre_headers: dict[str, GenreHeaderRow] = {}
        self._collapsed_genres: set[str] = set()
        self._nav_rows: dict[str, Gtk.ListBoxRow] = {}
        self._nav_list_bottom     = None
        self._update_check_btn    = None
        self._notif_check_btn     = None
        self._section_stack       = None
        self._sidebar_stack       = None
        self._section_title_label = None
        self._content_stack       = None
        self._home_flowbox        = None
        self._favorites_list      = None
        self._favorites_search    = None
        self._explore_list        = None
        self._explore_search      = None
        self._explore_status      = None
        self._explore_stack       = None
        self._header_search       = None
        self._sleep_timer_id      = None
        self._sleep_remaining     = 0
        self._current_cover_data  = None
        self._cover_fullscreen_active = False
        self._mini_mode      = False
        self._normal_win_size = None
        self._pending_uri    = None   # pista restaurada, aún sin reproducir

        self._config       = load_config()
        self._theme_mode   = self._config.get('theme_mode', 'system')
        self._color_scheme = self._config.get('color_scheme', 'aerx')
        if self._color_scheme not in self.COLOR_SCHEMES:
            self._color_scheme = 'aerx'
        Adw.StyleManager.get_default().set_color_scheme(
            self._THEME_SCHEME_MAP.get(self._theme_mode, Adw.ColorScheme.DEFAULT)
        )

        self._install_material_icons()
        self._install_cover_bg_css()
        self._install_material_css()
        self._sleep_btn           = None
        self._mp3_sort_mode       = 'filename'
        self._mp3_sort_btn        = None
        self._muted               = False
        self._last_nonzero_vol    = 0.8
        self._vol_btn              = None
        self._last_notified_title = ''
        self._song_history        = SongHistory(load_history())
        self._history_save_timer  = None
        self._history_btn         = None
        self._recorder            = None
        self._install_kind        = None   # 'deb' | 'flatpak' | 'source', al primer aviso
        self._update_toast        = None
        self._update_progress_toast = None
        self._update_busy         = False
        self._record_tick_id      = None
        self._record_btn          = None
        self._stop_btn            = None
        self._live_lbl            = None
        self._speed_btn           = None
        rate = self._config.get('podcast_rate', 1.0)
        self._podcast_rate        = rate if rate in PODCAST_RATES else 1.0

        self._favorites: set[str] = set(self._config.get('favorites', []))
        self._music_folder = self._config.get(
            'music_folder',
            GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_MUSIC)
            or str(Path.home() / 'musica'))
        self._check_updates_on_startup = self._config.get('check_updates_on_startup', True)
        self._desktop_notifications    = self._config.get('desktop_notifications', True)
        self._saved_volume  = self._config.get('volume', 0.8)
        if self._saved_volume > 0.0001:
            self._last_nonzero_vol = self._saved_volume
        self._play_mode     = self._config.get('play_mode', 'sequential')
        self._volume_save_timer = None
        self._player.set_volume(self._saved_volume)

        self._build_ui()
        self.connect('close-request', self._on_close_request)
        self._inhibit_cookie = 0
        self._mpris_art = (None, '')   # (hash de la carátula, URL file:// escrita)
        self._mpris = mpris.Mpris(self, mpris.desktop_entry_name())
        GLib.idle_add(self._load_builtin_stations)
        GLib.idle_add(self._load_persistent_mp3s)
        GLib.idle_add(self._restore_last_session)
        if self._check_updates_on_startup:
            GLib.timeout_add(1500, self._check_updates_silently)
        GLib.idle_add(self._warn_missing_dependencies)
    # ── MP3 cache persistence ──────────────────────────────────────────────────

    def _on_close_request(self, _win):
        self._stop_recording(wait=2)
        if self._sleep_timer_id:
            GLib.source_remove(self._sleep_timer_id)
        self._set_inhibit(False)
        self._mpris.close()
        self._save_mp3_cache_sync()
        self._flush_history_save()
        self._flush_eq_save_sync()
        self._player.dispose()
        return False  # allow the window to close
