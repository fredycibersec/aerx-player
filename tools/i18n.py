#!/usr/bin/env python3
"""Herramienta de traducciones de ÆRx Player (solo Python, sin gettext).

  python3 tools/i18n.py extract        regenera po/aerx-player.pot desde el código
  python3 tools/i18n.py update         lleva los textos nuevos a todos los .po
  python3 tools/i18n.py new fr "Français"   crea po/fr.po listo para traducir
  python3 tools/i18n.py stats          cuánto falta en cada idioma
  python3 tools/i18n.py check          lo que mira la CI: .pot al día y
                                       los {marcadores} iguales en cada traducción

Ver po/README.md.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from aerx.i18n import PO_DIR, parse_po  # noqa: E402

DOMAIN = 'aerx-player'
POT = PO_DIR / f'{DOMAIN}.pot'
SOURCES = [ROOT / 'aerx']
KEYWORDS = {'_': 1, 'N_': 1, 'ngettext': 2}

PLURAL_FORMS = {
    # Los idiomas que no estén aquí reciben la forma de dos (n != 1), que hay
    # que revisar a mano en la cabecera si el idioma tiene otras reglas.
    'ja': 'nplurals=1; plural=0;', 'ko': 'nplurals=1; plural=0;',
    'zh': 'nplurals=1; plural=0;', 'tr': 'nplurals=1; plural=0;',
    'fr': 'nplurals=2; plural=(n > 1);', 'pt_BR': 'nplurals=2; plural=(n > 1);',
    'ru': 'nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);',
    'uk': 'nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);',
    'pl': 'nplurals=3; plural=(n==1 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);',
}
DEFAULT_PLURAL = 'nplurals=2; plural=(n != 1);'

PLACEHOLDER = re.compile(r'\{[^{}]*\}')


# ── Extracción ─────────────────────────────────────────────────────────────────

def extract() -> dict:
    """{clave: [referencias]}; clave = msgid o (msgid, msgid_plural)."""
    found: dict = {}
    for base in SOURCES:
        for path in sorted(base.rglob('*.py')):
            rel = path.relative_to(ROOT).as_posix()
            tree = ast.parse(path.read_text(encoding='utf-8'), rel)
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id in KEYWORDS):
                    continue
                nargs = KEYWORDS[node.func.id]
                args = node.args[:nargs]
                if len(args) < nargs or not all(
                        isinstance(a, ast.Constant) and isinstance(a.value, str) for a in args):
                    raise SystemExit(
                        f'{rel}:{node.lineno}: {node.func.id}() necesita texto literal '
                        '(usa .format() después, no f-strings)')
                key = args[0].value if nargs == 1 else (args[0].value, args[1].value)
                found.setdefault(key, []).append((rel, node.lineno))
    # En el orden del código (ast.walk va por niveles): diffs estables.
    ordered = sorted(found.items(), key=lambda kv: min(kv[1]))
    return {k: [f'{f}:{n}' for f, n in sorted(set(refs))] for k, refs in ordered}


def _q(s: str) -> str:
    s = s.replace('\\', '\\\\').replace('"', '\\"').replace('\t', '\\t')
    if '\n' in s.rstrip('\n') or len(s) > 70:
        parts = s.split('\n')
        lines = [p + ('\\n' if i < len(parts) - 1 else '') for i, p in enumerate(parts)]
        lines = [ln for ln in lines if ln]
        return '""\n' + '\n'.join(f'"{ln}"' for ln in lines)
    return '"' + s.replace('\n', '\\n') + '"'


def _entry(key, refs, trans=None, nplurals=2) -> str:
    out = [f'#: {" ".join(refs)}'] if refs else []
    if isinstance(key, tuple):
        forms = trans if isinstance(trans, list) else [''] * nplurals
        out += [f'msgid {_q(key[0])}', f'msgid_plural {_q(key[1])}']
        out += [f'msgstr[{i}] {_q(f)}' for i, f in enumerate(forms)]
    else:
        if any(c in key for c in '{}') and PLACEHOLDER.search(key):
            out.insert(len(out), '#, python-brace-format')
        out += [f'msgid {_q(key)}', f'msgstr {_q(trans or "")}']
    return '\n'.join(out)


def _header(fields: dict) -> str:
    body = ''.join(f'{k}: {v}\n' for k, v in fields.items())
    return f'msgid ""\nmsgstr {_q(body)}'


def render(found: dict, header: dict, trans: dict | None = None) -> str:
    nplurals = int(re.search(r'nplurals=(\d+)', header.get('Plural-Forms', DEFAULT_PLURAL)).group(1))
    trans = trans or {}
    blocks = [_header(header)]
    for key, refs in found.items():
        blocks.append(_entry(key, refs, trans.get(key), nplurals))
    return '\n\n'.join(blocks) + '\n'


def pot_text(found: dict) -> str:
    return render(found, {
        'Project-Id-Version': DOMAIN,
        'MIME-Version': '1.0',
        'Content-Type': 'text/plain; charset=UTF-8',
        'Content-Transfer-Encoding': '8bit',
        'Language': '',
        'X-Language-Name': '',
        'Plural-Forms': DEFAULT_PLURAL,
    })


def po_files() -> list[Path]:
    return sorted(PO_DIR.glob('*.po'))


# ── Órdenes ────────────────────────────────────────────────────────────────────

def cmd_extract():
    found = extract()
    PO_DIR.mkdir(exist_ok=True)
    POT.write_text(pot_text(found), encoding='utf-8')
    print(f'{POT.relative_to(ROOT)}: {len(found)} textos')
    return found


def cmd_update():
    found = cmd_extract()
    for po in po_files():
        header, trans = parse_po(po.read_text(encoding='utf-8'))
        po.write_text(render(found, header, trans), encoding='utf-8')
        done = sum(1 for k in found if k in trans)
        print(f'{po.relative_to(ROOT)}: {done}/{len(found)} traducidos')


def cmd_new(code: str, name: str):
    if not re.fullmatch(r'[a-z]{2,3}(_[A-Z]{2})?', code):
        raise SystemExit('Código de idioma no válido (ej.: fr, pt_BR)')
    po = PO_DIR / f'{code}.po'
    if po.exists():
        raise SystemExit(f'{po.relative_to(ROOT)} ya existe: usa «update»')
    found = extract()
    header = {
        'Project-Id-Version': DOMAIN,
        'MIME-Version': '1.0',
        'Content-Type': 'text/plain; charset=UTF-8',
        'Content-Transfer-Encoding': '8bit',
        'Language': code,
        'X-Language-Name': name,
        'Plural-Forms': PLURAL_FORMS.get(code, PLURAL_FORMS.get(code.split('_')[0], DEFAULT_PLURAL)),
    }
    po.write_text(render(found, header), encoding='utf-8')
    print(f'Creado {po.relative_to(ROOT)} con {len(found)} textos por traducir.')
    print('Revisa Plural-Forms en la cabecera si tu idioma no usa dos formas.')


def _placeholders(s: str) -> set:
    return set(PLACEHOLDER.findall(s))


def problems() -> list[str]:
    found = extract()
    out = []
    if not POT.exists() or POT.read_text(encoding='utf-8') != pot_text(found):
        out.append(f'{POT.relative_to(ROOT)} no está al día: ejecuta python3 tools/i18n.py update')
    for po in po_files():
        header, trans = parse_po(po.read_text(encoding='utf-8'))
        rel = po.relative_to(ROOT)
        if not header.get('X-Language-Name'):
            out.append(f'{rel}: falta X-Language-Name en la cabecera')
        for key, value in trans.items():
            src = key if isinstance(key, str) else key[1]
            for v in (value if isinstance(value, list) else [value]):
                if _placeholders(v) - _placeholders(src) - (
                        _placeholders(key[0]) if isinstance(key, tuple) else set()):
                    out.append(f'{rel}: marcador desconocido en «{v}» (original «{src}»)')
            if isinstance(key, str) and _placeholders(key) != _placeholders(value):
                out.append(f'{rel}: los marcadores no coinciden: «{key}» → «{value}»')
    return out


def cmd_stats():
    # translator-credits puede quedarse vacío: no cuenta como pendiente
    found = [k for k in extract() if k != 'translator-credits']
    for po in po_files():
        _, trans = parse_po(po.read_text(encoding='utf-8'))
        done = sum(1 for k in found if k in trans)
        print(f'{po.stem:6} {done:4}/{len(found)}  ({100 * done // max(len(found), 1)} %)')


def main(argv: list[str]):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    if cmd == 'extract':
        cmd_extract()
    elif cmd == 'update':
        cmd_update()
    elif cmd == 'new' and len(args) == 2:
        cmd_new(*args)
    elif cmd == 'stats':
        cmd_stats()
    elif cmd == 'check':
        errs = problems()
        print('\n'.join(errs) or 'Traducciones en orden.')
        return 1 if errs else 0
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
