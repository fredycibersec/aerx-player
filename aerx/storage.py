"""Guardado y carga de la configuración, cachés y datos de podcasts (sin GTK)."""

import logging
import json
import hashlib
import os
import tempfile
import threading
from pathlib import Path

from aerx.paths import CACHE_FILE, CONFIG_DIR, CONFIG_FILE, HISTORY_FILE, PODCASTS_FILE, PODCAST_DOWNLOAD_DIR, STATIONS_FILE
from aerx.core import netsafe

log = logging.getLogger('aerx')


def load_stations_file() -> list:
    try:
        with open(STATIONS_FILE) as f:
            return json.load(f)
    except Exception:
        return []
def load_config() -> dict:
    try:
        with open(CONFIG_FILE) as f:
            data = json.load(f)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}
_SAVE_LOCK = threading.Lock()
def atomic_write_json(path: Path, data) -> None:
    """Escritura atómica y serializada: evita que dos hilos (p.ej. guardar
    ajustes y guardar caché de podcasts casi a la vez) entrelacen bytes del
    mismo fichero y lo corrompan en silencio."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with _SAVE_LOCK:
        fd, tmp_path = tempfile.mkstemp(dir=str(CONFIG_DIR), prefix=f'.{path.name}.', suffix='.tmp')
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(data, f, indent=2)
            os.replace(tmp_path, path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
def save_config(cfg: dict):
    atomic_write_json(CONFIG_FILE, cfg)
def load_mp3_cache() -> list:
    try:
        with open(CACHE_FILE) as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []
def save_mp3_cache(tracks: list):
    atomic_write_json(CACHE_FILE, tracks)
def load_podcasts_data() -> dict:
    try:
        with open(PODCASTS_FILE) as f:
            data = json.load(f)
            if isinstance(data, dict):
                data.setdefault('subscriptions', [])
                data.setdefault('episodes', {})
                return data
    except Exception:
        log.debug('Error ignorado', exc_info=True)
    return {'subscriptions': [], 'episodes': {}}
def save_podcasts_data(data: dict):
    atomic_write_json(PODCASTS_FILE, data)
def load_history() -> list:
    """Historial de canciones de la radio (lista de dicts, la más reciente primero)."""
    try:
        with open(HISTORY_FILE) as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []
def save_history(entries: list):
    try:
        atomic_write_json(HISTORY_FILE, entries)
    except Exception as e:
        log.warning('No se pudo guardar el historial: %s', e)
def episode_download_path(guid: str, audio_url: str) -> Path:
    ext = netsafe.safe_audio_ext(audio_url)
    name = hashlib.sha1(guid.encode('utf-8')).hexdigest()
    return PODCAST_DOWNLOAD_DIR / f'{name}{ext}'
