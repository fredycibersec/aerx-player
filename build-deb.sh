#!/usr/bin/env bash
# ÆRx Player – construye el paquete .deb
# Uso: bash build-deb.sh
# Requiere: dpkg-deb (paquete dpkg-dev)
set -euo pipefail

APP_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"

PKG_NAME="aerx-player"
PKG_VERSION="${PKG_VERSION:-1.2.1}"
PKG_ARCH="all"
PKG_FILE="${PKG_NAME}_${PKG_VERSION}_${PKG_ARCH}.deb"

STAGE="${APP_DIR}/dist/.stage/${PKG_NAME}_${PKG_VERSION}"
INSTALL_DIR="usr/share/aerx-player"

# ── Limpieza previa ──────────────────────────────────────────────────────────
rm -rf "$STAGE"

# ── Árbol de instalación ─────────────────────────────────────────────────────
echo "==> Preparando árbol de instalación…"

install -d \
    "$STAGE/DEBIAN" \
    "$STAGE/$INSTALL_DIR/data" \
    "$STAGE/usr/bin" \
    "$STAGE/usr/share/applications" \
    "$STAGE/usr/share/icons/hicolor/512x512/apps" \
    "$STAGE/usr/share/icons/hicolor/256x256/apps" \
    "$STAGE/usr/share/icons/hicolor/128x128/apps" \
    "$STAGE/usr/share/icons/hicolor/64x64/apps"  \
    "$STAGE/usr/share/icons/hicolor/48x48/apps"  \
    "$STAGE/usr/share/icons/hicolor/32x32/apps"  \
    "$STAGE/usr/share/icons/hicolor/16x16/apps"  \
    "$STAGE/usr/share/icons/hicolor/scalable/apps" \
    "$STAGE/usr/share/doc/$PKG_NAME"

# Fuentes Python: el lanzador main.py y el paquete aerx/ completo (todos sus
# módulos, sin cachés: así los módulos nuevos no se quedan fuera).
install -m644 "$APP_DIR/main.py" "$STAGE/$INSTALL_DIR/main.py"
(cd "$APP_DIR" && find aerx -name '*.py' -not -path '*/__pycache__/*') | while read -r f; do
    install -Dm644 "$APP_DIR/$f" "$STAGE/$INSTALL_DIR/$f"
done

# Datos
install -m644 "$APP_DIR/data/spanish_stations.json" \
              "$STAGE/$INSTALL_DIR/data/spanish_stations.json"

# Traducciones: los .po se leen tal cual (aerx/i18n.py), sin compilar.
install -d "$STAGE/$INSTALL_DIR/po"
install -m644 "$APP_DIR"/po/*.po "$STAGE/$INSTALL_DIR/po/"

# Estilos Material Design 3
for f in style-m3-base.css style-m3-light.css style-m3-dark.css wave-light.svg wave-dark.svg; do
    install -m644 "$APP_DIR/data/$f" "$STAGE/$INSTALL_DIR/data/$f"
done

# Hero banner (cabecera de la vista de inicio)
install -m644 "$APP_DIR/data/hero-banner.png" \
              "$STAGE/$INSTALL_DIR/data/hero-banner.png"

# Esquemas de color (paletas M3 completas seleccionables en Ajustes)
install -d "$STAGE/$INSTALL_DIR/data/schemes"
install -m644 "$APP_DIR"/data/schemes/*.css "$APP_DIR"/data/schemes/*.svg \
              "$STAGE/$INSTALL_DIR/data/schemes/"

# Logo ÆRx (cabecera y hero, cargado vía DATA_DIR / 'icons' / 'aerx-mark.svg')
install -d "$STAGE/$INSTALL_DIR/data/icons"
install -m644 "$APP_DIR/data/icons/aerx-mark.svg" \
              "$STAGE/$INSTALL_DIR/data/icons/aerx-mark.svg"

# Iconos Material Symbols (tema symbolic propio, cargado vía add_search_path)
install -d "$STAGE/$INSTALL_DIR/data/icons/hicolor/scalable/actions"
install -m644 "$APP_DIR"/data/icons/hicolor/scalable/actions/*.svg \
              "$STAGE/$INSTALL_DIR/data/icons/hicolor/scalable/actions/"

# Lanzador en /usr/bin
cat > "$STAGE/usr/bin/aerx" << 'LAUNCHER'
#!/usr/bin/env bash
exec python3 /usr/share/aerx-player/main.py "$@"
LAUNCHER
chmod 755 "$STAGE/usr/bin/aerx"

# Entrada del escritorio
sed "s|AERX_BIN|/usr/bin/aerx|g" "$APP_DIR/io.github.fredycibersec.AerxPlayer.desktop" \
    > "$STAGE/usr/share/applications/io.github.fredycibersec.AerxPlayer.desktop"
chmod 644 "$STAGE/usr/share/applications/io.github.fredycibersec.AerxPlayer.desktop"

# Iconos (icono de app ÆRx Player, ver assets/branding/aerx-player-icon.svg)
for SIZE in 16 32 48 64 128 256 512; do
    install -m644 "$APP_DIR/data/icons/hicolor/${SIZE}x${SIZE}/apps/aerx-player.png" \
        "$STAGE/usr/share/icons/hicolor/${SIZE}x${SIZE}/apps/aerx-player.png"
done
install -m644 "$APP_DIR/data/icons/hicolor/scalable/apps/aerx-player.svg" \
    "$STAGE/usr/share/icons/hicolor/scalable/apps/aerx-player.svg"

# Copyright mínimo
cat > "$STAGE/usr/share/doc/$PKG_NAME/copyright" << 'COPYRIGHT'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: aerx-player
Upstream-Contact: sarumanthegrey@proton.me

Files: *
Copyright: 2026 SaruMan <sarumanthegrey@proton.me>
License: GPL-3.0
COPYRIGHT

# ── DEBIAN/control ───────────────────────────────────────────────────────────
INSTALLED_KB=$(du -sk "$STAGE" | cut -f1)

cat > "$STAGE/DEBIAN/control" << EOF
Package: ${PKG_NAME}
Version: ${PKG_VERSION}
Architecture: ${PKG_ARCH}
Maintainer: SaruMan <sarumanthegrey@proton.me>
Installed-Size: ${INSTALLED_KB}
Depends: python3 (>= 3.10),
 python3-gi,
 python3-gi-cairo,
 gir1.2-gtk-4.0,
 gir1.2-adw-1,
 gir1.2-gstreamer-1.0,
 gir1.2-gst-plugins-base-1.0,
 gir1.2-gdkpixbuf-2.0,
 gstreamer1.0-plugins-base,
 gstreamer1.0-plugins-good,
 python3-requests,
 python3-mutagen,
 python3-defusedxml,
 fonts-inter
Recommends: gstreamer1.0-plugins-bad,
 gstreamer1.0-plugins-ugly,
 gstreamer1.0-libav,
 python3-mutagen,
 python3-defusedxml
Section: sound
Priority: optional
Description: Radio online, podcasts y reproductor de audio local
 Aplicación GTK4/Adwaita (Material Design 3) para escuchar emisoras de
 radio españolas en línea, suscribirte a podcasts y reproducir archivos
 de audio locales (MP3, FLAC, OGG, AAC, M4A, WAV, OPUS).
 .
 Incluye más de 20 emisoras preconfiguradas (RNE, SER, Cadena 100,
 Rock FM, Los 40, Cadena Dial, Café del Mar…), descubrimiento de
 nuevas emisoras mediante la API de Radio Browser y búsqueda/descarga
 de podcasts vía iTunes Search API.
 .
 Características:
  - Podcasts: búsqueda, suscripción y descarga de episodios
  - Edición de etiquetas ID3/FLAC/MP4 y búsqueda automática de carátula
  - Lista de emisoras por géneros colapsables con sección de Favoritas
  - Añadir emisoras manualmente; exportar e importar favoritos en JSON
  - Sleep timer configurable (15/30/60/90 min)
  - Notificaciones de escritorio al cambiar el tema en radio
  - Atajos de teclado: Espacio=play/pause, ←/→=anterior/siguiente, M=mute
  - Ordenar lista MP3 por nombre, título, artista o álbum
  - Visualizador de espectro multi-modo (6 estilos)
  - Caché persistente de lista MP3 y carpeta configurable con escaneo recursivo
  - Interfaz responsiva con panel lateral adaptable (Adw.OverlaySplitView)
EOF

# ── DEBIAN/postinst ───────────────────────────────────────────────────────────
cat > "$STAGE/DEBIAN/postinst" << 'POSTINST'
#!/bin/bash
set -e
case "$1" in
    configure)
        gtk-update-icon-cache    -f -t /usr/share/icons/hicolor 2>/dev/null || true
        update-desktop-database  /usr/share/applications         2>/dev/null || true
        ;;
esac
POSTINST
chmod 755 "$STAGE/DEBIAN/postinst"

# ── DEBIAN/postrm ─────────────────────────────────────────────────────────────
cat > "$STAGE/DEBIAN/postrm" << 'POSTRM'
#!/bin/bash
set -e
case "$1" in
    remove|purge)
        gtk-update-icon-cache    -f -t /usr/share/icons/hicolor 2>/dev/null || true
        update-desktop-database  /usr/share/applications         2>/dev/null || true
        ;;
esac
POSTRM
chmod 755 "$STAGE/DEBIAN/postrm"

# ── md5sums ───────────────────────────────────────────────────────────────────
(cd "$STAGE" && find . -type f ! -path './DEBIAN/*' -exec md5sum {} \; \
    | sed 's|\./||' > DEBIAN/md5sums)

# ── Construir .deb ────────────────────────────────────────────────────────────
echo "==> Construyendo ${PKG_FILE}…"
mkdir -p "$APP_DIR/dist"
dpkg-deb --build --root-owner-group "$STAGE" "$APP_DIR/dist/$PKG_FILE"

echo ""
echo "✓  Paquete listo: dist/${PKG_FILE}"
echo ""
echo "   Instalar:      sudo apt install ./dist/${PKG_FILE}"
echo "   Desinstalar:   sudo apt remove ${PKG_NAME}"
echo "   Información:   dpkg -I dist/${PKG_FILE}"
