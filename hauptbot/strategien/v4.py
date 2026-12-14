"""Strategie v4 - Trend-Mix, strengere Schwankungs-Bremse, Take-Profit (Version vom 10.12.2026).
Backtest mit dem Bot-Code (reproduzieren.py): groesstes Minus BTC -32 %/-21 %, ETH -33 %/-23 %
(2018-22/2023-26). Die frueher genannten -16 bis -29 % stammten aus einem separaten Testskript."""
VERSION = "v4"
BESCHREIBUNG = "Trend-Mix 50/100/200 x Schwankungs-Bremse (40 %/Jahr) + Take-Profit: ab +40 % halbe Position"
TP_SCHWELLE = 0.40
ZIEL_SCHWANKUNG = 0.40

def _bremse(schluss, ziel_schwankung):
    r = [schluss[i] / schluss[i - 1] - 1 for i in range(len(schluss) - 30, len(schluss))]
    m = sum(r) / len(r)
    s = (sum((x - m) ** 2 for x in r) / (len(r) - 1)) ** 0.5 * 365 ** 0.5
    return 1.0 if s == 0 else min(1.0, ziel_schwankung / s)

def ziel(schluss, z):
    """schluss: Tagesschlusskurse bis gestern. z: Zustand dict (merkt sich Einstieg und Take-Profit).
    Rueckgabe: (Anteil 0..1, Begruendung)."""
    jetzt = schluss[-1]
    trend = sum(jetzt > sum(schluss[-n:]) / n for n in (50, 100, 200)) / 3
    b = _bremse(schluss, ZIEL_SCHWANKUNG)
    if trend == 0:
        z["einstieg"], z["tp_erreicht"] = None, False
    elif not z.get("einstieg"):
        z["einstieg"], z["tp_erreicht"] = jetzt, False
    if z.get("einstieg") and jetzt > z["einstieg"] * (1 + TP_SCHWELLE):
        z["tp_erreicht"] = True
    faktor = 0.5 if z.get("tp_erreicht") else 1.0
    grund = f"Trend {trend:.0%}, Bremse {b:.0%}" + (", Take-Profit aktiv (halbe Position)" if faktor < 1 else "")
    return trend * b * faktor, grund
