#!/usr/bin/env python3
"""ÆRx Player – Radio y Audio. Reproductor de radio online y archivos de audio.

Punto de entrada: el código está en el paquete ``aerx/``. Se mantiene este
fichero para que ``python3 main.py`` y los lanzadores del .deb y del
Flatpak sigan funcionando igual.
"""
from aerx.ui.app import main

if __name__ == '__main__':
    main()
