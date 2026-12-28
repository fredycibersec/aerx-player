"""Rutas de datos y configuración (sin GTK ni GLib).

Directorio de datos de usuario: ~/.local/share/aerx-player en una
instalación normal y ~/.var/app/<id>/data/aerx-player dentro de Flatpak
(Flatpak redefine XDG_DATA_HOME). Es lo mismo que devolvía
GLib.get_user_data_dir(), incluido %LOCALAPPDATA% en Windows.
"""
import os
import shutil
from pathlib import Path

DATA_DIR      = Path(__file__).resolve().parent.parent / 'data'
STATIONS_FILE = DATA_DIR / 'spanish_stations.json'


def user_data_dir() -> Path:
    if os.name == 'nt':
        local = os.environ.get('LOCALAPPDATA')
        if local:
            return Path(local)
    xdg = os.environ.get('XDG_DATA_HOME')
    if xdg and os.path.isabs(xdg):
        return Path(xdg)
    return Path.home() / '.local' / 'share'


CONFIG_DIR    = user_data_dir() / 'aerx-player'
IS_FLATPAK    = bool(os.environ.get('FLATPAK_ID'))
CONFIG_FILE   = CONFIG_DIR / 'config.json'
CACHE_FILE    = CONFIG_DIR / 'mp3_cache.json'
PODCASTS_FILE = CONFIG_DIR / 'podcasts.json'
HISTORY_FILE  = CONFIG_DIR / 'history.json'
PODCAST_DOWNLOAD_DIR = CONFIG_DIR / 'podcast_downloads'

_LEGACY_CONFIG_DIR = user_data_dir() / 'radioes'


def migrate_legacy_config_dir():
    """Migra la config de la beta anterior (RadioES, ~/.local/share/radioes) a la
    nueva ruta de ÆRx Player en el primer arranque tras el rebrand. No pisa una
    carpeta nueva que ya exista (p.ej. tras una instalación limpia)."""
    if CONFIG_DIR.exists() or not _LEGACY_CONFIG_DIR.exists():
        return
    try:
        shutil.move(str(_LEGACY_CONFIG_DIR), str(CONFIG_DIR))
    except OSError:
        pass
