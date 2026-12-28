"""MPRIS 2 (org.mpris.MediaPlayer2) sobre D-Bus con Gio, sin dependencias
extra. Da teclas multimedia, los controles de reproducción del panel de
GNOME/KDE y la pantalla de bloqueo.

La ventana implementa un pequeño adaptador (ver `MprisHost`): esta clase
solo traduce entre D-Bus y esos métodos, y emite PropertiesChanged cuando la
ventana avisa con `update()`.
"""

from __future__ import annotations

import logging
import os
from typing import Protocol

from gi.repository import Gio, GLib

from aerx import APP_ID

log = logging.getLogger('aerx.mpris')

BUS_NAME  = 'org.mpris.MediaPlayer2.aerx_player'
OBJ_PATH  = '/org/mpris/MediaPlayer2'
ROOT_IFACE   = 'org.mpris.MediaPlayer2'
PLAYER_IFACE = 'org.mpris.MediaPlayer2.Player'
NO_TRACK  = '/org/mpris/MediaPlayer2/TrackList/NoTrack'
TRACK_ID  = '/io/github/fredycibersec/AerxPlayer/track/current'

_XML = """
<node>
  <interface name="org.mpris.MediaPlayer2">
    <method name="Raise"/>
    <method name="Quit"/>
    <property name="CanQuit" type="b" access="read"/>
    <property name="CanRaise" type="b" access="read"/>
    <property name="HasTrackList" type="b" access="read"/>
    <property name="Identity" type="s" access="read"/>
    <property name="DesktopEntry" type="s" access="read"/>
    <property name="SupportedUriSchemes" type="as" access="read"/>
    <property name="SupportedMimeTypes" type="as" access="read"/>
  </interface>
  <interface name="org.mpris.MediaPlayer2.Player">
    <method name="Next"/>
    <method name="Previous"/>
    <method name="Pause"/>
    <method name="PlayPause"/>
    <method name="Stop"/>
    <method name="Play"/>
    <method name="Seek"><arg direction="in" name="Offset" type="x"/></method>
    <method name="SetPosition">
      <arg direction="in" name="TrackId" type="o"/>
      <arg direction="in" name="Position" type="x"/>
    </method>
    <method name="OpenUri"><arg direction="in" name="Uri" type="s"/></method>
    <signal name="Seeked"><arg name="Position" type="x"/></signal>
    <property name="PlaybackStatus" type="s" access="read"/>
    <property name="LoopStatus" type="s" access="read"/>
    <property name="Rate" type="d" access="read"/>
    <property name="Shuffle" type="b" access="read"/>
    <property name="Metadata" type="a{sv}" access="read"/>
    <property name="Volume" type="d" access="readwrite"/>
    <property name="Position" type="x" access="read"/>
    <property name="MinimumRate" type="d" access="read"/>
    <property name="MaximumRate" type="d" access="read"/>
    <property name="CanGoNext" type="b" access="read"/>
    <property name="CanGoPrevious" type="b" access="read"/>
    <property name="CanPlay" type="b" access="read"/>
    <property name="CanPause" type="b" access="read"/>
    <property name="CanSeek" type="b" access="read"/>
    <property name="CanControl" type="b" access="read"/>
  </interface>
</node>
"""


class MprisHost(Protocol):
    """Lo que la ventana tiene que ofrecer."""
    def mpris_state(self) -> dict: ...
    def mpris_position_us(self) -> int: ...
    def mpris_action(self, action: str, *args) -> None: ...


class Mpris:
    def __init__(self, host: MprisHost, desktop_entry: str):
        self._host = host
        self._desktop_entry = desktop_entry
        self._conn: Gio.DBusConnection | None = None
        self._reg_ids: list[int] = []
        self._owner_id = 0
        self._last: dict[str, GLib.Variant] = {}
        self._node = Gio.DBusNodeInfo.new_for_xml(_XML)
        self._owner_id = Gio.bus_own_name(
            Gio.BusType.SESSION, BUS_NAME, Gio.BusNameOwnerFlags.NONE,
            self._on_bus_acquired, None, None)

    def close(self):
        if self._conn:
            for rid in self._reg_ids:
                self._conn.unregister_object(rid)
        self._reg_ids = []
        if self._owner_id:
            Gio.bus_unown_name(self._owner_id)
            self._owner_id = 0

    # ── Registro ──────────────────────────────────────────────────────────────

    def _on_bus_acquired(self, conn, _name):
        self._conn = conn
        for iface in self._node.interfaces:
            try:
                rid = conn.register_object(OBJ_PATH, iface, self._on_call,
                                           self._on_get, self._on_set)
                self._reg_ids.append(rid)
            except GLib.Error:
                log.warning('No se pudo registrar %s en D-Bus', iface.name, exc_info=True)
        self._last = self._player_props()

    # ── Propiedades ──────────────────────────────────────────────────────────

    def _root_props(self) -> dict[str, GLib.Variant]:
        return {
            'CanQuit':             GLib.Variant('b', True),
            'CanRaise':            GLib.Variant('b', True),
            'HasTrackList':        GLib.Variant('b', False),
            'Identity':            GLib.Variant('s', 'ÆRx Player'),
            'DesktopEntry':        GLib.Variant('s', self._desktop_entry),
            'SupportedUriSchemes': GLib.Variant('as', []),
            'SupportedMimeTypes':  GLib.Variant('as', []),
        }

    def _metadata(self, st: dict) -> GLib.Variant:
        if not st.get('has_track'):
            return GLib.Variant('a{sv}', {'mpris:trackid': GLib.Variant('o', NO_TRACK)})
        md = {'mpris:trackid': GLib.Variant('o', TRACK_ID)}
        if st.get('title'):
            md['xesam:title'] = GLib.Variant('s', st['title'])
        if st.get('artist'):
            md['xesam:artist'] = GLib.Variant('as', [st['artist']])
        if st.get('album'):
            md['xesam:album'] = GLib.Variant('s', st['album'])
        if st.get('length_us', 0) > 0:
            md['mpris:length'] = GLib.Variant('x', int(st['length_us']))
        if st.get('art_url'):
            md['mpris:artUrl'] = GLib.Variant('s', st['art_url'])
        return GLib.Variant('a{sv}', md)

    def _player_props(self) -> dict[str, GLib.Variant]:
        st = self._host.mpris_state()
        rate = float(st.get('rate', 1.0))
        return {
            'PlaybackStatus': GLib.Variant('s', st.get('status', 'Stopped')),
            'LoopStatus':     GLib.Variant('s', st.get('loop', 'None')),
            'Rate':           GLib.Variant('d', rate),
            'Shuffle':        GLib.Variant('b', bool(st.get('shuffle'))),
            'Metadata':       self._metadata(st),
            'Volume':         GLib.Variant('d', float(st.get('volume', 1.0))),
            # Rate es de solo lectura: el rango solo tiene que contenerla.
            'MinimumRate':    GLib.Variant('d', min(1.0, rate)),
            'MaximumRate':    GLib.Variant('d', max(1.0, rate)),
            'CanGoNext':      GLib.Variant('b', bool(st.get('can_next'))),
            'CanGoPrevious':  GLib.Variant('b', bool(st.get('can_prev'))),
            'CanPlay':        GLib.Variant('b', bool(st.get('can_play'))),
            # En radio no hay pausa (ver RadioWindow._on_play_pause).
            'CanPause':       GLib.Variant('b', bool(st.get('can_pause'))),
            'CanSeek':        GLib.Variant('b', bool(st.get('can_seek'))),
            'CanControl':     GLib.Variant('b', True),
        }

    def _on_get(self, _conn, _sender, _path, iface, prop):
        if iface == ROOT_IFACE:
            return self._root_props().get(prop)
        if prop == 'Position':
            return GLib.Variant('x', int(self._host.mpris_position_us()))
        return self._player_props().get(prop)

    def _on_set(self, _conn, _sender, _path, iface, prop, value):
        if iface == PLAYER_IFACE and prop == 'Volume':
            self._host.mpris_action('volume', max(0.0, min(1.0, value.unpack())))
            return True
        return False

    def update(self):
        """La ventana llama aquí cuando cambia el estado: se emite
        PropertiesChanged solo con lo que ha cambiado."""
        if not self._conn:
            return
        props = self._player_props()
        changed = {k: v for k, v in props.items()
                   if k not in self._last or not v.equal(self._last[k])}
        self._last = props
        if changed:
            self._emit('org.freedesktop.DBus.Properties', 'PropertiesChanged',
                       GLib.Variant('(sa{sv}as)', (PLAYER_IFACE, changed, [])))

    def seeked(self, position_us: int):
        if self._conn:
            self._emit(PLAYER_IFACE, 'Seeked', GLib.Variant('(x)', (int(position_us),)))

    def _emit(self, iface, signal, params):
        try:
            self._conn.emit_signal(None, OBJ_PATH, iface, signal, params)
        except GLib.Error:
            log.debug('No se pudo emitir %s.%s', iface, signal, exc_info=True)

    # ── Métodos ──────────────────────────────────────────────────────────────

    def _on_call(self, _conn, _sender, _path, iface, method, params, invocation):
        args = params.unpack()
        if iface == ROOT_IFACE and method in ('Raise', 'Quit'):
            self._host.mpris_action(method.lower())
        elif iface == PLAYER_IFACE and method == 'SetPosition':
            track_id, pos = args
            if track_id == TRACK_ID:
                self._host.mpris_action('set_position', int(pos))
        elif iface == PLAYER_IFACE and method == 'Seek':
            self._host.mpris_action('seek', int(args[0]))
        elif iface == PLAYER_IFACE and method == 'OpenUri':
            # No se aceptan URIs desde fuera: cualquier proceso de la sesión
            # podría pedir abrir lo que quisiera.
            invocation.return_dbus_error('org.mpris.MediaPlayer2.Error.NotSupported',
                                         'OpenUri no está soportado')
            return
        elif iface == PLAYER_IFACE and method in (
                'Next', 'Previous', 'Pause', 'PlayPause', 'Stop', 'Play'):
            self._host.mpris_action(method.lower())
        else:
            invocation.return_dbus_error('org.freedesktop.DBus.Error.UnknownMethod',
                                         f'Método desconocido: {method}')
            return
        invocation.return_value(None)


def desktop_entry_name() -> str:
    """Nombre del .desktop (sin extensión): el app-id en todas las instalaciones."""
    return os.environ.get('FLATPAK_ID') or APP_ID
