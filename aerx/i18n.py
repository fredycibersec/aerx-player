"""Traducciones de la interfaz.

Los textos del código están en español (es el idioma original) y se marcan
con ``_()``; ``ngettext()`` para los que cambian con un número y ``N_()``
para marcar sin traducir todavía (tablas que se traducen al mostrarlas).

Cada idioma es un fichero ``po/<código>.po`` que se lee tal cual, sin
compilar: para añadir uno basta con crear ese fichero (ver po/README.md);
el selector de Ajustes lo encuentra solo. No usa GTK, así que se puede
configurar antes de cargarlo para que Adwaita hable el mismo idioma.
"""

from __future__ import annotations

import ast
import gettext as _gettext
import locale
import logging
import os
from pathlib import Path

log = logging.getLogger(__name__)

SOURCE_LANGUAGE = 'es'
SOURCE_LANGUAGE_NAME = 'Español'
# Si el sistema está en un idioma sin traducción, mejor inglés que español.
FALLBACK_LANGUAGE = 'en'

PO_DIR = Path(__file__).resolve().parent.parent / 'po'

_catalog: dict = {}
_plural = lambda n: int(n != 1)  # noqa: E731
_current = SOURCE_LANGUAGE


# ── Lectura de .po ─────────────────────────────────────────────────────────────

def _unquote(s: str) -> str:
    return ast.literal_eval(s) if s.startswith('"') else ''


def parse_po(text: str) -> tuple[dict, dict]:
    """Devuelve (cabecera, entradas). Las entradas van por clave: msgid, o
    (msgid, msgid_plural) con la lista de formas. Se saltan las vacías y las
    marcadas como fuzzy (traducción dudosa: mejor el original)."""
    entries: dict = {}
    header: dict = {}
    cur: dict = {}
    field = None

    def flush():
        if 'msgid' not in cur:
            return
        msgid = cur['msgid']
        if cur.get('fuzzy') and msgid:
            return
        if 'msgid_plural' in cur:
            forms = [cur.get(f'msgstr[{i}]', '') for i in range(10) if f'msgstr[{i}]' in cur]
            if forms and all(forms):
                entries[(msgid, cur['msgid_plural'])] = forms
        elif msgid == '':
            for line in cur.get('msgstr', '').splitlines():
                k, _, v = line.partition(':')
                if k.strip():
                    header[k.strip()] = v.strip()
        elif cur.get('msgstr'):
            entries[msgid] = cur['msgstr']

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            flush(); cur = {}; field = None
            continue
        if line.startswith('#,') and 'fuzzy' in line:
            flush(); cur = {'fuzzy': True}; field = None
            continue
        if line.startswith('#'):
            continue
        if line.startswith('"'):
            if field:
                cur[field] = cur.get(field, '') + _unquote(line)
            continue
        key, _, rest = line.partition(' ')
        if key == 'msgid' and 'msgid' in cur:
            # Entradas sin línea en blanco entre medias.
            flush(); cur = {}
        field = key
        cur[field] = _unquote(rest.strip())
    flush()
    return header, entries


def _read_header(path: Path) -> dict:
    try:
        text = path.read_text(encoding='utf-8')
    except OSError:
        return {}
    # La cabecera es la primera entrada: basta con leer hasta el primer hueco.
    head, _ = parse_po(text.split('\n\n', 1)[0])
    return head


# ── Idiomas disponibles ────────────────────────────────────────────────────────

def available_languages() -> list[tuple[str, str]]:
    """[(código, nombre en su idioma)], el original primero."""
    langs = [(SOURCE_LANGUAGE, SOURCE_LANGUAGE_NAME)]
    if PO_DIR.is_dir():
        for po in sorted(PO_DIR.glob('*.po')):
            name = _read_header(po).get('X-Language-Name') or po.stem
            langs.append((po.stem, name))
    return langs


def _system_languages() -> list[str]:
    names: list[str] = []
    for var in ('LANGUAGE', 'LC_ALL', 'LC_MESSAGES', 'LANG'):
        val = os.environ.get(var)
        if val:
            names += val.split(':')
            if var != 'LANGUAGE':
                break
    if not names:
        try:
            loc = locale.getlocale()[0]
        except ValueError:
            loc = None
        if loc:
            names.append(loc)
    return [n.split('.')[0].split('@')[0] for n in names if n and n not in ('C', 'POSIX')]


def resolve_language(choice: str | None) -> str:
    """Código efectivo para la preferencia guardada ('' o None = sistema)."""
    codes = [c for c, _ in available_languages()]
    if choice and choice in codes:
        return choice
    for name in _system_languages():
        for cand in (name, name.split('_')[0]):
            if cand in codes:
                return cand
    return FALLBACK_LANGUAGE if FALLBACK_LANGUAGE in codes else SOURCE_LANGUAGE


# ── Activación ─────────────────────────────────────────────────────────────────

def setup(choice: str | None = None) -> str:
    """Activa el idioma elegido (o el del sistema) y lo devuelve. Llamar antes
    de crear la interfaz; cambiarlo luego solo afecta a los textos nuevos."""
    global _catalog, _plural, _current
    # AERX_LANGUAGE manda sobre Ajustes: tests, capturas, probar un idioma.
    choice = os.environ.get('AERX_LANGUAGE') or choice
    lang = resolve_language(choice)
    _catalog, _plural, _current = {}, (lambda n: int(n != 1)), lang
    if lang != SOURCE_LANGUAGE:
        po = PO_DIR / f'{lang}.po'
        try:
            header, _catalog = parse_po(po.read_text(encoding='utf-8'))
            forms = header.get('Plural-Forms', '')
            if 'plural=' in forms:
                expr = forms.split('plural=', 1)[1].rstrip(';').strip()
                _plural = _gettext.c2py(expr)
        except (OSError, ValueError, SyntaxError) as e:
            log.warning('No se pudo cargar la traducción %s: %s', po, e)
            _catalog = {}
    if choice:
        # GTK y Adwaita (diálogos propios, «Cerrar»…) leen LANGUAGE la primera
        # vez que traducen algo: que coincidan con la app.
        os.environ['LANGUAGE'] = lang
    return lang


def current_language() -> str:
    return _current


def _(msgid: str) -> str:
    return _catalog.get(msgid) or msgid


def N_(msgid: str) -> str:
    return msgid


def ngettext(singular: str, plural: str, n: int) -> str:
    forms = _catalog.get((singular, plural))
    if forms:
        idx = _plural(n)
        if 0 <= idx < len(forms):
            return forms[idx]
    return singular if n == 1 else plural
