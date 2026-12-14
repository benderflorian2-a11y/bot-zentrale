"""Indikatoren OHNE Blick in die Zukunft: der Wert an Stelle i nutzt nur Daten bis einschliesslich i.
Alle Funktionen geben eine Liste gleicher Laenge zurueck; None, solange zu wenig Daten vorliegen.
Wer am Tag i handelt, darf nur Werte bis i-1 verwenden (das erzwingt die Backtest-Maschine)."""
import math

def sma(x, n):
    out, s = [None] * len(x), 0.0
    for i, v in enumerate(x):
        s += v
        if i >= n:
            s -= x[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out

def ema(x, n):
    out, k, e = [None] * len(x), 2 / (n + 1), None
    for i, v in enumerate(x):
        if i == n - 1:
            e = sum(x[:n]) / n
        elif i >= n:
            e = v * k + e * (1 - k)
        out[i] = e
    return out

def rsi(x, n=14):
    out = [None] * len(x)
    if len(x) <= n:
        return out
    d = [0.0] + [b - a for a, b in zip(x, x[1:])]
    auf = sum(max(v, 0) for v in d[1:n + 1]) / n
    ab = sum(max(-v, 0) for v in d[1:n + 1]) / n
    out[n] = 100.0 if ab == 0 else 100 - 100 / (1 + auf / ab)
    for i in range(n + 1, len(x)):
        auf = (auf * (n - 1) + max(d[i], 0)) / n
        ab = (ab * (n - 1) + max(-d[i], 0)) / n
        out[i] = 100.0 if ab == 0 else 100 - 100 / (1 + auf / ab)
    return out

def macd(x, schnell=12, langsam=26, signal=9):
    a, b = ema(x, schnell), ema(x, langsam)
    linie = [None if (p is None or q is None) else p - q for p, q in zip(a, b)]
    start = next((i for i, v in enumerate(linie) if v is not None), len(x))
    sig = [None] * len(x)
    werte = linie[start:]
    if len(werte) >= signal:
        e = ema(werte, signal)
        sig[start:] = e
    hist = [None if (l is None or s is None) else l - s for l, s in zip(linie, sig)]
    return linie, sig, hist

def atr(hoch, tief, schluss, n=14):
    """Wilder-ATR. Ohne Hoch/Tief (nur Schlusskurse) -> Betrag der Tagesaenderung als Ersatz."""
    tr = [None] * len(schluss)
    for i in range(len(schluss)):
        if hoch and tief and hoch[i] is not None and tief[i] is not None:
            vor = schluss[i - 1] if i else schluss[i]
            tr[i] = max(hoch[i] - tief[i], abs(hoch[i] - vor), abs(tief[i] - vor))
        else:
            tr[i] = abs(schluss[i] - schluss[i - 1]) if i else 0.0
    out, a = [None] * len(schluss), None
    for i in range(1, len(schluss)):
        if i == n:
            a = sum(tr[1:n + 1]) / n
        elif i > n:
            a = (a * (n - 1) + tr[i]) / n
        out[i] = a
    return out

def bollinger(x, n=20, k=2.0):
    mitte = sma(x, n)
    oben, unten = [None] * len(x), [None] * len(x)
    for i in range(n - 1, len(x)):
        f = x[i - n + 1:i + 1]
        m = mitte[i]
        sd = math.sqrt(sum((v - m) ** 2 for v in f) / n)
        oben[i], unten[i] = m + k * sd, m - k * sd
    return unten, mitte, oben

def vwap_rollend(schluss, volumen, n=20):
    """Rollender VWAP der letzten n Tage (Tagesdaten haben keinen Intraday-VWAP)."""
    out = [None] * len(schluss)
    for i in range(n - 1, len(schluss)):
        v = volumen[i - n + 1:i + 1]
        s = sum(v)
        out[i] = sum(p * q for p, q in zip(schluss[i - n + 1:i + 1], v)) / s if s else None
    return out

def donchian(x, n):
    """Hoechster und tiefster Schluss der letzten n Tage BIS EINSCHLIESSLICH i."""
    hi, lo = [None] * len(x), [None] * len(x)
    for i in range(n - 1, len(x)):
        f = x[i - n + 1:i + 1]
        hi[i], lo[i] = max(f), min(f)
    return lo, hi

def volatilitaet(x, n=30, jahr=365):
    out = [None] * len(x)
    r = [0.0] + [b / a - 1 for a, b in zip(x, x[1:])]
    for i in range(n, len(x)):
        f = r[i - n + 1:i + 1]
        m = sum(f) / n
        out[i] = math.sqrt(sum((v - m) ** 2 for v in f) / (n - 1)) * math.sqrt(jahr)
    return out

def effizienz(x, n=30):
    """Kaufman-Effizienz: 1 = gerader Trend, ~0 = Hin und Her (Seitwaertsmarkt)."""
    out = [None] * len(x)
    for i in range(n, len(x)):
        weg = sum(abs(x[j] - x[j - 1]) for j in range(i - n + 1, i + 1))
        out[i] = abs(x[i] - x[i - n]) / weg if weg else 0.0
    return out

def regime(x, n=30, vol_grenze=0.8, eff_grenze=0.25, jahr=365):
    """Marktphase je Tag: 'trend_auf', 'trend_ab', 'seitwaerts', 'wild' (None am Anfang)."""
    v, e = volatilitaet(x, n, jahr), effizienz(x, n)
    out = [None] * len(x)
    for i in range(n, len(x)):
        if v[i] > vol_grenze:
            out[i] = "wild"
        elif e[i] < eff_grenze:
            out[i] = "seitwaerts"
        else:
            out[i] = "trend_auf" if x[i] > x[i - n] else "trend_ab"
    return out
