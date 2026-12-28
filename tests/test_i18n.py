import importlib.util
from pathlib import Path

import pytest

from aerx import i18n

ROOT = Path(__file__).resolve().parent.parent

PO = '''msgid ""
msgstr ""
"Language: xx\\n"
"X-Language-Name: Test\\n"
"Plural-Forms: nplurals=3; plural=(n==1 ? 0 : n<5 ? 1 : 2);\\n"

#: aerx/a.py:1
msgid "Hola"
msgstr "Hello"

#, fuzzy
msgid "Dudoso"
msgstr "Doubtful"

msgid "Sin traducir"
msgstr ""

msgid "{n} emisora"
msgid_plural "{n} emisoras"
msgstr[0] "{n} one"
msgstr[1] "{n} "
"few"
msgstr[2] "{n} many"
'''


@pytest.fixture
def po_dir(tmp_path, monkeypatch):
    (tmp_path / 'xx.po').write_text(PO, encoding='utf-8')
    monkeypatch.setattr(i18n, 'PO_DIR', tmp_path)
    monkeypatch.delenv('AERX_LANGUAGE', raising=False)
    monkeypatch.delenv('LANGUAGE', raising=False)
    yield tmp_path
    i18n.setup('es')


def test_parse_po_skips_fuzzy_and_empty():
    header, entries = i18n.parse_po(PO)
    assert header['X-Language-Name'] == 'Test'
    assert entries['Hola'] == 'Hello'
    assert 'Dudoso' not in entries and 'Sin traducir' not in entries
    assert entries[('{n} emisora', '{n} emisoras')] == ['{n} one', '{n} few', '{n} many']


def test_setup_translates_with_plural_rule(po_dir):
    assert i18n.setup('xx') == 'xx'
    assert i18n._('Hola') == 'Hello'
    assert i18n._('Sin traducir') == 'Sin traducir'
    assert [i18n.ngettext('{n} emisora', '{n} emisoras', n) for n in (1, 3, 7)] == [
        '{n} one', '{n} few', '{n} many']


def test_source_language_is_identity(po_dir):
    assert i18n.setup('es') == 'es'
    assert i18n._('Hola') == 'Hola'
    assert i18n.ngettext('{n} emisora', '{n} emisoras', 2) == '{n} emisoras'


def test_available_languages_come_from_po_files(po_dir):
    assert i18n.available_languages() == [('es', 'Español'), ('xx', 'Test')]


def test_resolve_language(po_dir, monkeypatch):
    monkeypatch.setenv('LANG', 'xx_YY.UTF-8')
    monkeypatch.delenv('LC_ALL', raising=False)
    monkeypatch.delenv('LC_MESSAGES', raising=False)
    assert i18n.resolve_language(None) == 'xx'          # del sistema
    assert i18n.resolve_language('es') == 'es'          # elegido en Ajustes
    assert i18n.resolve_language('zz') == 'xx'          # ya no existe: sistema
    monkeypatch.setenv('LANG', 'fr_FR.UTF-8')
    assert i18n.resolve_language(None) == 'es'          # sin 'en': el original


def test_env_override(po_dir, monkeypatch):
    monkeypatch.setenv('AERX_LANGUAGE', 'xx')
    assert i18n.setup('es') == 'xx'


def _tool():
    spec = importlib.util.spec_from_file_location('i18n_tool', ROOT / 'tools' / 'i18n.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_translations_are_consistent():
    """El .pot al día con el código y los {marcadores} intactos en cada .po."""
    assert _tool().problems() == []


def test_pot_roundtrip():
    tool = _tool()
    found = {'Hola': ['a.py:1'], 'Línea\ncon "comillas"': ['a.py:2'],
             ('{n} emisora', '{n} emisoras'): ['a.py:3']}
    _, entries = i18n.parse_po(tool.render(
        found, {'Plural-Forms': 'nplurals=2; plural=(n != 1);'},
        {'Hola': 'Hello', 'Línea\ncon "comillas"': 'Line\nwith "quotes"',
         ('{n} emisora', '{n} emisoras'): ['{n} station', '{n} stations']}))
    assert entries == {'Hola': 'Hello', 'Línea\ncon "comillas"': 'Line\nwith "quotes"',
                       ('{n} emisora', '{n} emisoras'): ['{n} station', '{n} stations']}
