"""Tabla de atajos: sin duplicados, cada acción existe y las teclas casan."""

import pytest

Gdk = pytest.importorskip('gi.repository.Gdk')
shortcuts = pytest.importorskip('aerx.ui.window.shortcuts')

CTRL = Gdk.ModifierType.CONTROL_MASK
SHIFT = Gdk.ModifierType.SHIFT_MASK
NONE = Gdk.ModifierType(0)


@pytest.fixture(scope='module')
def bindings():
    return shortcuts.build_bindings()


def test_table_is_consistent(bindings):
    keys = [(k, int(m)) for k, m, *_ in bindings]
    assert len(keys) == len(set(keys)), 'atajo repetido'
    for _k, _m, method, _t, _a in bindings:
        assert callable(getattr(shortcuts.ShortcutsMixin, method, None)), method


@pytest.mark.parametrize('keyval, state, method', [
    (Gdk.KEY_space, NONE, '_sc_play_pause'),
    (Gdk.KEY_space, CTRL, '_sc_play_pause'),
    (Gdk.KEY_m, NONE, '_sc_mute'),
    (Gdk.KEY_M, SHIFT, '_sc_mute'),          # con Mayús también
    (Gdk.KEY_m, CTRL, '_sc_mini'),           # Ctrl+M no es silenciar
    (Gdk.KEY_question, CTRL | SHIFT, '_sc_help'),   # «?» lleva Mayús
    (Gdk.KEY_greater, SHIFT, '_sc_speed'),
    (Gdk.KEY_Left, CTRL, '_sc_prev'),
    (Gdk.KEY_R, CTRL | SHIFT, '_sc_record'),
])
def test_match(bindings, keyval, state, method):
    assert shortcuts.match(bindings, keyval, state)[0] == method


@pytest.mark.parametrize('keyval, state', [
    (Gdk.KEY_a, NONE),
    (Gdk.KEY_s, CTRL),                       # Ctrl+S no está asignado
    (Gdk.KEY_space, Gdk.ModifierType.ALT_MASK),
])
def test_no_match(bindings, keyval, state):
    assert shortcuts.match(bindings, keyval, state) is None
