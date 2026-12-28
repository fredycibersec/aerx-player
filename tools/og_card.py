#!/usr/bin/env python3
"""Regenera la tarjeta Open Graph de la web (site/og-card.png, 1200×627).

Parte de la tarjeta actual y solo cambia la versión de la pastilla y la
frase bajo el titular, con la fuente Inter de la web, renderizado con Chrome
o Chromium sin interfaz:

    python3 tools/og_card.py 1.3 "Libre y gratuito. Ahora con …"

La frase debe acabar antes de la captura de la derecha (x ≈ 640): si se pasa,
se avisa y no se escribe nada.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARD = ROOT / 'site' / 'og-card.png'
FONT = ROOT / 'site' / 'fonts' / 'inter-latin-wght.woff2'
BROWSERS = ('google-chrome', 'chromium', 'chromium-browser', 'brave-browser')

HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: Inter; src: url(font.woff2) format('woff2'); font-weight: 100 900; }}
html, body {{ margin: 0; width: 1200px; height: 627px; overflow: hidden; background: url(base.png); }}
.cov {{ position: absolute; background: #131522; }}
.pill {{ position: absolute; left: 303px; top: 77px; height: 29px; padding: 0 12px;
  border: 1px solid #272b43; border-radius: 16px; font: 600 18px/29px Inter; color: #c5cae0;
  letter-spacing: -0.2px; }}
.tag {{ position: absolute; left: 72px; top: 313px; font: 400 24px/1 Inter; color: #c5cae0;
  white-space: nowrap; }}
</style></head><body>
<div class="cov" style="left:298px;top:72px;width:60px;height:42px"></div>
<div class="cov" style="left:66px;top:305px;width:585px;height:42px"></div>
<div class="pill">{version}</div><div class="tag">{tagline}</div>
</body></html>"""


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 1
    version, tagline = argv
    browser = next((b for b in BROWSERS if shutil.which(b)), None)
    if not browser:
        print('Hace falta Chrome o Chromium.')
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        shutil.copy(CARD, d / 'base.png')
        shutil.copy(FONT, d / 'font.woff2')
        esc = lambda s: s.replace('&', '&amp;').replace('<', '&lt;')  # noqa: E731
        (d / 'card.html').write_text(HTML.format(version=esc(version), tagline=esc(tagline)),
                                     encoding='utf-8')
        out = d / 'out.png'
        subprocess.run([browser, '--headless=new', '--disable-gpu', '--hide-scrollbars',
                        f'--user-data-dir={d / "profile"}', '--window-size=1200,627',
                        '--force-device-scale-factor=1', f'--screenshot={out}',
                        (d / 'card.html').as_uri()], check=True, capture_output=True)
        try:
            from PIL import Image
        except ImportError:
            Image = None
        if Image:
            im = Image.open(out).convert('RGB')
            right = max((x for x in range(560, 660) for y in range(310, 342)
                         if sum(im.getpixel((x, y))) > 300), default=0)
            if right > 640:
                print(f'La frase es demasiado larga (acaba en x={right}, máximo 640).')
                return 1
        shutil.copy(out, CARD)
    print(f'Escrita {CARD.relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
