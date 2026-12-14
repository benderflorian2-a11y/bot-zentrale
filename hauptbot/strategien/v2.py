"""Strategie v2 - Trend-Mix mit Schwankungs-Bremse (Version vom 10.12.2026)."""
VERSION = "v2"
BESCHREIBUNG = "Trend-Mix 50/100/200 Tage x Schwankungs-Bremse (Ziel 50 %/Jahr)"

def _bremse(schluss, ziel_schwankung):
    r = [schluss[i] / schluss[i - 1] - 1 for i in range(len(schluss) - 30, len(schluss))]
    m = sum(r) / len(r)
    s = (sum((x - m) ** 2 for x in r) / (len(r) - 1)) ** 0.5 * 365 ** 0.5
    return 1.0 if s == 0 else min(1.0, ziel_schwankung / s)

def ziel(schluss, z):
    """schluss: Tagesschlusskurse bis gestern. z: Zustand (dict, wird nicht genutzt).
    Rueckgabe: (Anteil 0..1, Begruendung)."""
    jetzt = schluss[-1]
    trend = sum(jetzt > sum(schluss[-n:]) / n for n in (50, 100, 200)) / 3
    b = _bremse(schluss, 0.5)
    return trend * b, f"Trend {trend:.0%}, Bremse {b:.0%}"
