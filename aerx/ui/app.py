"""Arranque de la aplicación GTK."""

import logging
import sys
import os

from gi.repository import (
    Adw, GLib, Gio,
)

# Nombre propio ante PipeWire/PulseAudio: sin esto el stream aparece como
# "python3" y WirePlumber comparte el volumen/silencio guardado con
# cualquier otro script de Python que reproduzca audio.
GLib.set_application_name('ÆRx Player')
os.environ.setdefault(
    'PULSE_PROP', "application.name='ÆRx Player' application.icon_name=aerx-player")

from aerx import APP_ID, paths
from aerx.desktop import launcher

from aerx.ui.window import RadioWindow


# ── Application ────────────────────────────────────────────────────────────────

class RadioApp(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
        self.restart_requested = False   # lo activa el actualizador
        self.connect('activate', self._on_activate)

    def _on_activate(self, app):
        # Los iconos los instalan install.sh, el .deb o el Flatpak; la app ya
        # no escribe en ~/.local/share/icons en cada arranque.
        # Si ya está abierta (p. ej. al pulsar otra vez el lanzador), se trae
        # al frente la ventana existente en vez de crear una segunda.
        win = self.get_active_window() or RadioWindow(app)
        win.present()
def main():
    paths.migrate_legacy_config_dir()
    launcher.migrate_dock_favorite()
    # AERX_DEBUG=1 muestra también los errores que la app recupera sola.
    logging.basicConfig(
        level=logging.DEBUG if os.environ.get('AERX_DEBUG') else logging.WARNING,
        format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    app = RadioApp()
    status = app.run(sys.argv)
    if app.restart_requested:
        # Tras instalar una actualización: el mismo lanzador, con el código nuevo.
        os.execv(sys.executable, [sys.executable, *sys.argv])
    sys.exit(status)
