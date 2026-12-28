"""Ecualizador: ganancias, preajustes y su efecto real en GStreamer (sin
sonido: fakesink)."""

import math
import struct

import pytest

from aerx.core import equalizer as eq


def test_clamp_gains_tolerates_bad_config():
    assert eq.clamp_gains(None) == eq.FLAT
    assert eq.clamp_gains('abc') == eq.FLAT
    got = eq.clamp_gains([50, -50, 'x', None, float('nan'), float('inf'), 3.14159])
    assert got == (12.0, -12.0, 0.0, 0.0, 0.0, 0.0, 3.1, 0.0, 0.0, 0.0)
    assert len(eq.clamp_gains(range(20))) == 10


def test_presets_valid_and_matched():
    assert next(iter(eq.PRESETS)) == eq.DEFAULT_PRESET
    for name, gains in eq.PRESETS.items():
        assert len(gains) == len(eq.BANDS_HZ)
        assert eq.clamp_gains(gains) == tuple(float(g) for g in gains), name
        assert eq.match_preset(gains) == name
    assert eq.match_preset([1] * 10) == eq.CUSTOM
    assert len(set(map(tuple, eq.PRESETS.values()))) == len(eq.PRESETS)


def test_preamp_never_boosts():
    assert eq.preamp_db(eq.FLAT) == 0
    assert eq.preamp_db([-6] * 10) == 0
    assert eq.preamp_db(eq.PRESETS['Graves potentes']) == -6
    assert eq.preamp_factor([6] + [0] * 9) == pytest.approx(10 ** (-6 / 20))


# ── GStreamer ────────────────────────────────────────────────────────────────

Gst = pytest.importorskip('gi.repository.Gst')
Gst.init(None)
needs_eq = pytest.mark.skipif(Gst.ElementFactory.find('equalizer-10bands') is None,
                              reason='sin equalizer-10bands')


def _rms(gains, freq):
    """RMS de un seno de `freq` Hz tras volume + equalizer como en el player."""
    pipe = Gst.parse_launch(
        f'audiotestsrc wave=sine freq={freq} volume=0.25 num-buffers=40 samplesperbuffer=1024 '
        '! audio/x-raw,format=F32LE,rate=44100,channels=1 '
        '! volume name=pre ! equalizer-10bands name=eq '
        '! appsink name=out sync=false emit-signals=false')
    pipe.get_by_name('pre').set_property('volume', eq.preamp_factor(gains))
    for i, g in enumerate(eq.clamp_gains(gains)):
        pipe.get_by_name('eq').set_property(f'band{i}', g)
    sink = pipe.get_by_name('out')
    pipe.set_state(Gst.State.PLAYING)
    samples = []
    while True:
        sample = sink.emit('try-pull-sample', 5 * Gst.SECOND)
        if sample is None:
            break
        buf = sample.get_buffer()
        data = buf.extract_dup(0, buf.get_size())
        samples += struct.unpack(f'<{len(data) // 4}f', data)
    pipe.set_state(Gst.State.NULL)
    tail = samples[len(samples) // 2:]          # sin el transitorio inicial
    return math.sqrt(sum(s * s for s in tail) / len(tail))


@needs_eq
def test_flat_is_transparent_and_bands_act():
    flat = _rms(eq.FLAT, 1000)
    assert flat == pytest.approx(0.25 / math.sqrt(2), rel=0.01)
    # Bajar 12 dB la banda de 1 kHz atenúa claramente un seno de 1 kHz…
    cut = [0] * 10
    cut[5] = -12
    assert _rms(cut, 947) < flat * 0.4
    # …y realzar los graves no satura: el preamp compensa la subida.
    boosted = _rms(eq.PRESETS['Graves potentes'], 60)
    assert boosted <= _rms(eq.FLAT, 60) * 1.1


@needs_eq
def test_player_applies_equalizer():
    from aerx.core.player import Player
    p = Player()
    try:
        assert p.eq_available
        p.set_equalizer(eq.PRESETS['Rock'])
        assert [p._eq_el.get_property(f'band{i}') for i in range(10)] == \
            list(map(float, eq.PRESETS['Rock']))
        assert p._eq_preamp_el.get_property('volume') == pytest.approx(eq.preamp_factor(eq.PRESETS['Rock']))
        p.set_equalizer(None)
        assert all(p._eq_el.get_property(f'band{i}') == 0 for i in range(10))
        assert p._eq_preamp_el.get_property('volume') == 1.0
    finally:
        p.dispose()
