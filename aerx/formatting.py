"""Formato de duraciones y fechas para mostrar (sin GTK)."""

from aerx.i18n import _



def fmt_duration_short(seconds: int) -> str:
    seconds = int(seconds or 0)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f'{h}:{m:02d}:{s:02d}'
    return f'{m}:{s:02d}'
def fmt_pub_date(raw: str) -> str:
    """RSS pubDate ('Tue, 21 Jul 2026 07:00:00 +0000') → 'dd/mm/aaaa', o
    el texto tal cual si no matchea el formato esperado."""
    import email.utils as _eu
    try:
        dt = _eu.parsedate_to_datetime(raw)
        # Formato de strftime: cada idioma pone el orden de su fecha.
        return dt.strftime(_('%d/%m/%Y'))
    except Exception:
        return raw[:16]
# ── Formatting ─────────────────────────────────────────────────────────────────

def fmt_time(ns: int) -> str:
    s = ns // 1_000_000_000
    return f'{s // 60}:{s % 60:02d}'
def decimal_separator() -> str:
    """Como 'translator-credits': cada .po traduce esta clave por su
    separador decimal ('.' en inglés); sin traducir, la coma del español."""
    sep = _('decimal-separator')
    return ',' if sep == 'decimal-separator' else sep


def fmt_rate(rate: float) -> str:
    """Velocidad de reproducción: 1.0 → «1×», 1.75 → «1,75×»."""
    return f'{rate:g}'.replace('.', decimal_separator()) + '×'
