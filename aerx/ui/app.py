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

from aerx import paths

from aerx.ui.window import RadioWindow


# ── Application ────────────────────────────────────────────────────────────────

class RadioApp(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id='es.aerx.player',
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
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
    # AERX_DEBUG=1 muestra también los errores que la app recupera sola.
    logging.basicConfig(
        level=logging.DEBUG if os.environ.get('AERX_DEBUG') else logging.WARNING,
        format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    app = RadioApp()
    sys.exit(app.run(sys.argv))
