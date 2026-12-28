"""Interfaz GTK4/libadwaita.

Las versiones de las bibliotecas se fijan aquí, antes de que ningún módulo
de la interfaz importe de ``gi.repository``. El idioma también: GTK y
Adwaita lo leen la primera vez que traducen algo.
"""
from aerx import i18n, storage

i18n.setup(storage.load_config().get('language'))

import gi  # noqa: E402

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
gi.require_version('Gst', '1.0')
gi.require_version('GdkPixbuf', '2.0')
gi.require_version('Pango', '1.0')
