#!/usr/bin/env python3
"""Regenera el logo de ÆRx a partir de assets/branding/aerx-player-headphones.png.

La imagen fuente son los auriculares con la Æ, con fondo transparente. Este
script genera:

- el icono de la app (cuadrado oscuro redondeado con los auriculares) en PNG
  de 16 a 512 px y en SVG, y su copia en assets/branding;
- la marca sin fondo (data/icons/aerx-mark.svg y assets/branding/aerx-player-symbol.svg);
- el dibujo de los logos completos (aerx-player-logo*.svg), que solo cambia la
  imagen <image id="headphones"> y deja igual el texto.

    python3 tools/brand_assets.py
"""
import base64
import io
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'assets' / 'branding' / 'aerx-player-headphones.png'
BRAND = ROOT / 'assets' / 'branding'
HICOLOR = ROOT / 'data' / 'icons' / 'hicolor'
SIZES = (16, 32, 48, 64, 128, 256, 512)
TILE_TOP, TILE_BOTTOM = (20, 26, 48), (11, 16, 32)   # el degradado del cuadrado de siempre


def _png_b64(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, 'PNG', optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


def _fit_height(img: Image.Image, h: int) -> Image.Image:
    return img.resize((round(h * img.width / img.height), h), Image.LANCZOS)


def tile_icon(hp: Image.Image, size: int) -> Image.Image:
    s = size * 4                                     # se dibuja a 4× y se reduce
    mask = Image.new('L', (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, s - 1, s - 1), radius=round(s * 112 / 512), fill=255)
    diag = Image.linear_gradient('L').resize((s, s))
    diag = Image.blend(diag, diag.rotate(90), 0.5).transpose(Image.FLIP_LEFT_RIGHT)
    bg = Image.composite(Image.new('RGBA', (s, s), TILE_BOTTOM + (255,)),
                         Image.new('RGBA', (s, s), TILE_TOP + (255,)), diag)
    out = Image.new('RGBA', (s, s), (0, 0, 0, 0))
    out.paste(bg, (0, 0), mask)
    art = _fit_height(hp, round(s * (0.80 if size <= 32 else 0.72)))
    out.alpha_composite(art, ((s - art.width) // 2, (s - art.height) // 2))
    out = out.resize((size, size), Image.LANCZOS)
    if size <= 32:                                   # más nitidez donde se pierde el detalle
        out = out.filter(ImageFilter.UnsharpMask(radius=0.6, percent=70, threshold=0))
        out = ImageEnhance.Color(out).enhance(1.12)
    return out


def svg_with_png(img: Image.Image, title: str, w: int, h: int) -> str:
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
            f'  <title>{title}</title>\n'
            f'  <image width="{w}" height="{h}" href="data:image/png;base64,{_png_b64(img)}"/>\n'
            f'</svg>\n')


def main():
    hp = Image.open(SRC).convert('RGBA')
    for size in SIZES:
        tile_icon(hp, size).save(HICOLOR / f'{size}x{size}' / 'apps' / 'aerx-player.png', optimize=True)
    (HICOLOR / 'scalable' / 'apps' / 'aerx-player.svg').write_text(
        svg_with_png(tile_icon(hp, 512), 'ÆRx Player — app icon', 512, 512))
    (BRAND / 'aerx-player-icon.svg').write_text(      # también favicon de la web: más ligero
        svg_with_png(tile_icon(hp, 256), 'ÆRx Player — app icon', 512, 512))

    mark = _fit_height(hp, 256)
    side = 256
    canvas = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    canvas.alpha_composite(mark, ((side - mark.width) // 2, 0))
    for path, title in ((ROOT / 'data' / 'icons' / 'aerx-mark.svg', 'ÆRx — marca'),
                        (BRAND / 'aerx-player-symbol.svg', 'ÆRx Player — symbol')):
        path.write_text(svg_with_png(canvas, title, side, side))

    art = _png_b64(_fit_height(hp, 600))
    for name in ('aerx-player-logo.svg', 'aerx-player-logo-light.svg'):
        p = BRAND / name
        s, n = re.subn(r'(<image id="headphones"[^>]*href=")data:image/png;base64,[^"]*"',
                       lambda m: f'{m.group(1)}data:image/png;base64,{art}"', p.read_text(), count=1)
        if n != 1:
            raise SystemExit(f'{name}: falta <image id="headphones">')
        p.write_text(s)


if __name__ == '__main__':
    main()
