"""Strategie v5 - Maximaler Gewinn mit Stop-Loss pro Trade (Version vom 10.12.2026).
Trend-Mix 50/100/200 Tage OHNE Schwankungs-Bremse (volle Position bei vollem Trend)
+ fester Stop-Loss 8 % unter dem Einstiegskurs (liegt als Stop-Market-Order bei Binance).
Nach einem Stop wird erst wieder eingestiegen, wenn der Trend einmal ganz vorbei war (alle drei
Durchschnitte unterschritten) und neu beginnt - so kauft der Bot nicht sofort in denselben Absturz.
Backtest mit dem Bot-Code (reproduzieren.py, Snapshot bis 09.12.2026, volle Position):
BTC 5,66x (2018-22) und 2,99x (2023-26), ETH 5,52x und 2,03x. Die frueher genannten 5,9x/3,0x/6,3x/2,1x
stammten aus einem separaten Testskript mit anderem Einstiegskurs fuer den Stop und sind ueberholt."""
VERSION = "v5"
BESCHREIBUNG = "Trend-Mix 50/100/200 ohne Bremse + Stop-Loss 8 % je Trade"
STOP_PROZENT = 0.08

def ziel(schluss, z):
    """schluss: Tagesschlusskurse bis gestern. z: Zustand (Einstieg, gestoppt).
    Rueckgabe: (Anteil 0..1, Begruendung)."""
    jetzt = schluss[-1]
    trend = sum(jetzt > sum(schluss[-n:]) / n for n in (50, 100, 200)) / 3
    if trend == 0:
        z["einstieg"], z["gestoppt"] = None, False
        return 0.0, "kein Trend"
    if z.get("gestoppt"):
        return 0.0, f"Trend {trend:.0%}, aber Stop-Loss ausgeloest - warte auf neuen Trend"
    if not z.get("einstieg"):
        z["einstieg"] = jetzt
    return trend, f"Trend {trend:.0%}, Einstieg {z['einstieg']:,.2f}, Stop {stoppreis(z):,.2f}"

def stoppreis(z):
    """Stop-Loss-Kurs fuer die offene Position (None = keine Position)."""
    return z["einstieg"] * (1 - STOP_PROZENT) if z.get("einstieg") and not z.get("gestoppt") else None

def gestoppt(z):
    """Vom Bot aufgerufen, wenn der Stop-Loss ausgefuehrt wurde."""
    z["gestoppt"], z["einstieg"] = True, None
