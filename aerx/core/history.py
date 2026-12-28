"""Historial de canciones escuchadas en la radio (títulos ICY), sin GTK.

Las emisoras envían el título como texto libre, casi siempre
«Artista - Canción». Aquí se normaliza, se descartan los repetidos y los
que solo repiten el nombre de la emisora, y se guarda con fecha.
"""

import math
import re
import time

MAX_ENTRIES = 500

_SPACES = re.compile(r'\s+')
# Separadores habituales entre artista y canción en los títulos ICY.
_SPLIT = re.compile(r'\s+[-–—]\s+')


def _clean(text) -> str:
    return _SPACES.sub(' ', str(text or '')).strip()


def split_icy_title(title: str) -> tuple[str, str]:
    """Separa «Artista - Canción» en (artista, canción). Si no hay
    separador, devuelve ('', título)."""
    title = _clean(title)
    parts = _SPLIT.split(title, maxsplit=1)
    if len(parts) == 2 and parts[0] and parts[1]:
        return parts[0], parts[1]
    return '', title


def _as_time(value) -> float:
    try:
        t = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    # fromtimestamp() falla con valores enormes: más allá del año 2100, nada.
    return t if math.isfinite(t) and 0 <= t < 4_102_444_800 else 0.0


class SongHistory:
    """Lista de canciones, de la más reciente a la más antigua."""

    def __init__(self, entries=None, max_entries: int = MAX_ENTRIES):
        self.max_entries = max_entries
        self.entries: list[dict] = []
        # Viene de un JSON en disco: cualquier forma rara se ignora.
        for e in entries if isinstance(entries, list) else []:
            if isinstance(e, dict) and _clean(e.get('title')):
                self.entries.append({
                    'title':   _clean(e.get('title')),
                    'artist':  _clean(e.get('artist')),
                    'station': _clean(e.get('station')),
                    'time':    _as_time(e.get('time')),
                })
        del self.entries[max_entries:]

    def add(self, title, artist='', station='', when: float | None = None) -> bool:
        """Añade una canción. Devuelve False si se descarta: vacía, igual
        que el nombre de la emisora o igual que la última de esa emisora."""
        title, artist, station = _clean(title), _clean(artist), _clean(station)
        if not artist:
            artist, title = split_icy_title(title)
        if not title or title.casefold() == station.casefold():
            return False
        key = (title.casefold(), artist.casefold())
        for e in self.entries:
            if e['station'] == station:
                if (e['title'].casefold(), e['artist'].casefold()) == key:
                    return False
                break
        self.entries.insert(0, {
            'title': title, 'artist': artist, 'station': station,
            'time': time.time() if when is None else when,
        })
        del self.entries[self.max_entries:]
        return True

    def clear(self):
        self.entries.clear()

    def to_list(self) -> list[dict]:
        return [dict(e) for e in self.entries]

    @staticmethod
    def as_text(entry: dict) -> str:
        """«Artista - Canción», para copiar o buscar."""
        if entry.get('artist'):
            return f"{entry['artist']} - {entry['title']}"
        return entry.get('title', '')
