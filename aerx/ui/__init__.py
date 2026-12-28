"""Interfaz GTK4/libadwaita.

Las versiones de las bibliotecas se fijan aquí, antes de que ningún módulo
de la interfaz importe de ``gi.repository``.
"""
import gi

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
gi.require_version('Gst', '1.0')
gi.require_version('GdkPixbuf', '2.0')
gi.require_version('Pango', '1.0')
