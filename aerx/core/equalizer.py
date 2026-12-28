"""Ecualizador de 10 bandas: bandas, preajustes y ganancias (sin GTK ni Gst).

Las frecuencias son las fijas del elemento equalizer-10bands de GStreamer;
las etiquetas usan los valores nominales habituales (31 Hz, 62 Hz…).
"""

import math

BANDS_HZ = (29, 59, 119, 237, 474, 947, 1889, 3770, 7523, 15011)
BAND_LABELS = ('31', '62', '125', '250', '500', '1k', '2k', '4k', '8k', '16k')
GAIN_MIN, GAIN_MAX = -12.0, 12.0
FLAT = (0.0,) * len(BANDS_HZ)

# Nombre visible → ganancias en dB. «Plano» primero: es el valor por defecto.
PRESETS = {
    'Plano':            FLAT,
    'Graves potentes':  (6, 5, 4, 2, 0, 0, 0, 0, 0, 0),
    'Menos graves':     (-6, -5, -3, -1, 0, 0, 0, 0, 0, 0),
    'Agudos brillantes': (0, 0, 0, 0, 0, 1, 2, 4, 5, 6),
    'Voz y podcasts':   (-4, -3, -1, 1, 3, 4, 4, 3, 1, 0),
    'Rock':             (4, 3, 2, 0, -1, -1, 1, 3, 4, 4),
    'Pop':              (-1, 1, 3, 4, 3, 0, -1, -1, 1, 2),
    'Jazz':             (3, 2, 1, 2, -1, -1, 0, 1, 2, 3),
    'Clásica':          (3, 2, 1, 0, 0, 0, -1, 1, 2, 3),
    'Electrónica':      (5, 4, 1, 0, -2, 1, 0, 1, 4, 5),
    'Acústica':         (3, 3, 2, 1, 1, 1, 2, 2, 2, 1),
    'Volumen bajo':     (5, 4, 2, 0, -1, 0, 0, 2, 4, 5),
}
DEFAULT_PRESET = 'Plano'
CUSTOM = 'Personalizado'


def clamp_gains(values) -> tuple:
    """Diez ganancias válidas a partir de lo guardado en la configuración:
    lo que no sea número (o NaN/inf) cuenta como 0 y se recorta al rango."""
    out = []
    try:
        items = list(values)[:len(BANDS_HZ)]
    except TypeError:
        items = []
    for v in items:
        try:
            f = float(v)
        except (TypeError, ValueError):
            f = 0.0
        if not math.isfinite(f):
            f = 0.0
        out.append(round(min(GAIN_MAX, max(GAIN_MIN, f)), 1))
    out += [0.0] * (len(BANDS_HZ) - len(out))
    return tuple(out)


def preamp_db(gains) -> float:
    """Atenuación previa para que las bandas realzadas no saturen: tanto
    como la mayor subida (0 si ninguna banda sube)."""
    return -max(0.0, max(gains, default=0.0))


def preamp_factor(gains) -> float:
    return 10 ** (preamp_db(gains) / 20)


def match_preset(gains) -> str:
    gains = clamp_gains(gains)
    for name, values in PRESETS.items():
        if clamp_gains(values) == gains:
            return name
    return CUSTOM


def is_flat(gains) -> bool:
    return all(g == 0 for g in clamp_gains(gains))
