#!/usr/bin/env bash
# ÆRx Player – instala dependencias del sistema, iconos y entrada del lanzador
set -e

APP_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
BINARY="$APP_DIR/bin/aerx"

# ── 1. Dependencias del sistema ──────────────────────────────────────────────
echo "==> Instalando dependencias del sistema…"
sudo apt-get update -qq
sudo apt-get install -y \
    python3-gi python3-gi-cairo \
    gir1.2-gtk-4.0 gir1.2-adw-1 \
    gir1.2-gst-plugins-base-1.0 gir1.2-gstreamer-1.0 \
    gir1.2-gdkpixbuf-2.0 gir1.2-rsvg-2.0 \
    gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly \
    gstreamer1.0-libav libgstreamer1.0-0 \
    python3-mutagen python3-requests python3-defusedxml \
    fonts-inter

# ── 2. Dependencias Python ───────────────────────────────────────────────────
# Desde los paquetes de la distro y no con `pip --user`: lo instalado con pip
# queda ligado a la versión menor de Python (~/.local/lib/python3.X) y
# desaparece en silencio al actualizar la distro (p. ej. 3.12 → 3.14),
# dejando la lista local sin carátulas.

# ── 3. Binario ejecutable ────────────────────────────────────────────────────
chmod +x "$BINARY"

# ── 4. Iconos (hicolor icon theme) ──────────────────────────────────────────
echo "==> Instalando iconos…"
ICON_SRC="$APP_DIR/data/icons/hicolor"
ICON_DST="$HOME/.local/share/icons/hicolor"

for SIZE in 16 32 48 64 128 256 512; do
    install -Dm644 "$ICON_SRC/${SIZE}x${SIZE}/apps/aerx-player.png" \
        "$ICON_DST/${SIZE}x${SIZE}/apps/aerx-player.png"
done
install -Dm644 "$ICON_SRC/scalable/apps/aerx-player.svg" \
    "$ICON_DST/scalable/apps/aerx-player.svg"

# Refresh icon cache (silent if gtk-update-icon-cache absent)
gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true

# ── 5. Entrada del lanzador (.desktop) ───────────────────────────────────────
echo "==> Instalando entrada del lanzador…"
DESK_DIR="$HOME/.local/share/applications"
mkdir -p "$DESK_DIR"

sed "s|AERX_BIN|$BINARY|g" "$APP_DIR/io.github.fredycibersec.AerxPlayer.desktop" \
    > "$DESK_DIR/io.github.fredycibersec.AerxPlayer.desktop"
# Nombre anterior a la 1.2
rm -f "$DESK_DIR/aerx-player.desktop"

# Refresh desktop database
update-desktop-database "$DESK_DIR" 2>/dev/null || true

# ── 6. Enlace simbólico opcional en ~/.local/bin ─────────────────────────────
BIN_LOCAL="$HOME/.local/bin"
mkdir -p "$BIN_LOCAL"
ln -sf "$BINARY" "$BIN_LOCAL/aerx"

echo ""
echo "✓ ÆRx Player instalado."
echo "  • Lanzar desde terminal:  aerx"
echo "  • Lanzar directo:         $BINARY"
echo "  • Buscarlo en el lanzador de apps como: ÆRx Player"
