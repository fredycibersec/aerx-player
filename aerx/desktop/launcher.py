"""Mantiene el icono anclado al dock de GNOME tras el cambio de app id.

Hasta la 1.1 el lanzador era aerx-player.desktop (.deb) o
es.aerx.player.desktop (Flatpak); desde la 1.2 es
io.github.fredycibersec.AerxPlayer.desktop. GNOME Shell guarda los favoritos
por nombre de archivo y oculta los que ya no existen, así que al actualizar
el icono desaparecía del dock. Aquí se sustituye el nombre antiguo por el
nuevo en la misma posición.
"""

import logging
import os

from gi.repository import Gio

from aerx import APP_ID

log = logging.getLogger(__name__)

NEW_DESKTOP_ID = f'{APP_ID}.desktop'
OLD_DESKTOP_IDS = ('aerx-player.desktop', 'es.aerx.player.desktop')
_SCHEMA, _KEY = 'org.gnome.shell', 'favorite-apps'


def replace_favorites(favorites, old_ids, new_id, installed) -> list | None:
    """Lista de favoritos con los ids antiguos cambiados por `new_id` en su
    sitio, o None si no hay nada que cambiar. `installed(id)` dice si existe
    el lanzador: un id antiguo que sigue instalado (p. ej. el Flatpak viejo
    aún sin desinstalar) no se toca."""
    if not installed(new_id):
        return None
    out, changed = [], False
    for fav in favorites:
        if fav in old_ids and not installed(fav):
            changed = True
            if new_id in out or new_id in favorites:
                continue          # ya estaba anclado: solo se quita el viejo
            fav = new_id
        out.append(fav)
    return out if changed else None


def _installed(desktop_id: str) -> bool:
    try:
        return Gio.DesktopAppInfo.new(desktop_id) is not None
    except (TypeError, ValueError):
        return False


def migrate_dock_favorite() -> None:
    if os.environ.get('FLATPAK_ID'):
        return            # el sandbox no ve los ajustes de GNOME Shell
    source = Gio.SettingsSchemaSource.get_default()
    if source is None or source.lookup(_SCHEMA, True) is None:
        return            # no es GNOME
    try:
        settings = Gio.Settings.new(_SCHEMA)
        new = replace_favorites(settings.get_strv(_KEY), OLD_DESKTOP_IDS,
                                NEW_DESKTOP_ID, _installed)
        if new is not None:
            settings.set_strv(_KEY, new)
            Gio.Settings.sync()
            log.info('Favorito del dock actualizado a %s', NEW_DESKTOP_ID)
    except Exception as exc:   # nunca debe impedir que arranque la app
        log.debug('No se pudo actualizar el favorito del dock: %s', exc)
