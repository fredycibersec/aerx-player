"""ÆRx Player – Radio y Audio, sin fronteras.

Estructura del paquete:
- ``aerx.core``: lógica sin interfaz (reproducción, emisoras, podcasts,
  etiquetas, carátulas, actualizaciones, validación de URLs).
- ``aerx.paths``, ``aerx.storage``, ``aerx.formatting``: rutas, guardado y
  formato, también sin GTK.
- ``aerx.desktop``: integración con el escritorio Linux (MPRIS).
- ``aerx.ui``: la interfaz GTK4/libadwaita.
"""

APP_VERSION = '1.2.2'
APP_ID = 'io.github.fredycibersec.AerxPlayer'
KOFI_URL    = 'https://ko-fi.com/saruman_dev'
