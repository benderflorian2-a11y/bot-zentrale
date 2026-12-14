"""Strategiebibliothek - unabhaengige Regeln, je Anlageklasse getrennt zu validieren.
Jede Strategie: vorbereiten(d) rechnet kausale Indikatoren, signal(i) -> (Ziel-Anteil 0..1, Stoppreis),
mit Daten bis einschliesslich i (gehandelt wird erst am Tag i+1, siehe kern/backtest.py).
GITTER = kleine Parameterauswahl fuer den Walk-forward (bewusst klein: weniger Overfitting).

Nicht enthalten, weil nicht ehrlich testbar: 'nachrichtenbasierte Risikosteuerung' (8) - es gibt kein
frei verfuegbares, zeitgenaues Nachrichtenarchiv fuer einen Backtest. Sie bleibt ein Filter, der Kaeufe
nur pausieren kann (nachrichten/), und wird im Papier-/Shadow-Betrieb gemessen.
"""
from . import indikatoren as ind

class Basis:
    name, warmup, GITTER = "basis", 1, [{}]
    def __init__(self, **p):
        self.p = p
        self.drin, self.einstieg_i, self.stoppreis = False, None, None
    def vorbereiten(self, d):
        self.d = d
    def gestoppt(self, i):
        self.drin, self.stoppreis = False, None
        self.nach_stop(i)
    def nach_stop(self, i):
        pass
    def rein(self, i, stop):
        self.drin, self.einstieg_i, self.stoppreis = True, i, stop
        return 1.0, stop
    def raus(self):
        self.drin, self.stoppreis = False, None
        return 0.0, None
    def halten(self):
        return 1.0, self.stoppreis

class KaufenHalten(Basis):
    name, warmup = "Kaufen und Halten (Vergleich)", 1
    def signal(self, i):
        return 1.0, None

class TrendMix(Basis):
    """1 Trendfolge (wie v5): Anteil = Zahl der Durchschnitte 50/100/200 unter dem Kurs / 3, fester Stop;
    nach Stop erst wieder, wenn der Trend einmal ganz vorbei war."""
    name, warmup = "1 Trendfolge (Trend-Mix 50/100/200)", 200
    GITTER = [{"stop": s} for s in (0.08, 0.12, 0.15)]
    def vorbereiten(self, d):
        self.d = d
        self.s = {n: ind.sma(d.c, n) for n in (50, 100, 200)}
        self.gesperrt, self.einstieg = False, None
    def nach_stop(self, i):
        self.gesperrt, self.einstieg = True, None
    def signal(self, i):
        c = self.d.c[i]
        if self.s[200][i] is None:
            return 0.0, None
        trend = sum(c > self.s[n][i] for n in (50, 100, 200)) / 3
        if trend == 0:
            self.gesperrt, self.einstieg = False, None
            return 0.0, None
        if self.gesperrt:
            return 0.0, None
        if self.einstieg is None:
            self.einstieg = c
        return trend, self.einstieg * (1 - self.p["stop"])

class Momentum(Basis):
    """2 Zeitreihen-Momentum: investiert, solange der Kurs ueber dem Kurs vor L Tagen liegt."""
    name, warmup = "2 Momentum", 250
    GITTER = [{"l": l} for l in (60, 120, 250)]
    def signal(self, i):
        c, l = self.d.c, self.p["l"]
        if i < l:
            return 0.0, None
        if c[i] > c[i - l]:
            return self.halten() if self.drin else self.rein(i, c[i] * 0.80)
        return self.raus()

class Ausbruch(Basis):
    """3 Breakout (Donchian): Kauf bei neuem N-Tage-Hoch, Verkauf bei M-Tage-Tief, Stop 2 ATR."""
    name, warmup = "3 Ausbruch (Donchian)", 60
    GITTER = [{"n": n, "m": m} for n in (20, 55) for m in (10, 20)]
    def vorbereiten(self, d):
        self.d = d
        _, self.hi = ind.donchian(d.c, self.p["n"])
        self.lo, _ = ind.donchian(d.c, self.p["m"])
        self.atr = ind.atr(d.h, d.l, d.c)
    def signal(self, i):
        c = self.d.c
        if i < 60 or self.atr[i] is None:
            return 0.0, None
        if not self.drin:
            return self.rein(i, c[i] - 2 * self.atr[i]) if c[i] > self.hi[i - 1] else (0.0, None)
        return self.raus() if c[i] < self.lo[i - 1] else self.halten()

class Ruecksetzer(Basis):
    """4 Pullback: im Aufwaertstrend (ueber 200-Tage-Schnitt) kaufen, wenn RSI(3) tief ist;
    raus, wenn der Kurs wieder ueber dem 5-Tage-Schnitt schliesst oder nach 10 Tagen; Stop 8 %."""
    name, warmup = "4 Ruecksetzer (Pullback)", 200
    GITTER = [{"rsi": r} for r in (10, 20, 30)]
    def vorbereiten(self, d):
        self.d, self.s200, self.s5, self.r = d, ind.sma(d.c, 200), ind.sma(d.c, 5), ind.rsi(d.c, 3)
    def signal(self, i):
        c = self.d.c[i]
        if self.s200[i] is None or self.r[i] is None:
            return 0.0, None
        if not self.drin:
            return self.rein(i, c * 0.92) if (c > self.s200[i] and self.r[i] < self.p["rsi"]) else (0.0, None)
        return self.raus() if (c > self.s5[i] or i - self.einstieg_i >= 10) else self.halten()

class MittelwertRueckkehr(Basis):
    """5 Mean Reversion: Kauf unter dem unteren Bollinger-Band, Verkauf an der Mitte, Stop 10 %."""
    name, warmup = "5 Mean Reversion (Bollinger)", 25
    GITTER = [{"k": k} for k in (1.5, 2.0, 2.5)]
    def vorbereiten(self, d):
        self.d = d
        self.u, self.m, _ = ind.bollinger(d.c, 20, self.p["k"])
    def signal(self, i):
        c = self.d.c[i]
        if self.u[i] is None:
            return 0.0, None
        if not self.drin:
            return self.rein(i, c * 0.90) if c < self.u[i] else (0.0, None)
        return self.raus() if c > self.m[i] else self.halten()

class VolaAusbruch(Basis):
    """6 Volatilitaets-Ausbruch: Tagesanstieg groesser als m x ATR ueber dem 50-Tage-Schnitt;
    raus unter dem 20-Tage-Schnitt; Stop 2 ATR."""
    name, warmup = "6 Volatilitaets-Ausbruch", 50
    GITTER = [{"m": m} for m in (1.0, 1.5)]
    def vorbereiten(self, d):
        self.d, self.atr, self.s50, self.s20 = d, ind.atr(d.h, d.l, d.c), ind.sma(d.c, 50), ind.sma(d.c, 20)
    def signal(self, i):
        c = self.d.c
        if self.s50[i] is None or self.atr[i - 1] is None:
            return 0.0, None
        if not self.drin:
            ok = c[i] - c[i - 1] > self.p["m"] * self.atr[i - 1] and c[i] > self.s50[i]
            return self.rein(i, c[i] - 2 * self.atr[i]) if ok else (0.0, None)
        return self.raus() if c[i] < self.s20[i] else self.halten()

class Volumen(Basis):
    """7 Volumen: steigender Tag mit f-fachem Volumen ueber dem 50-Tage-Schnitt; raus unter 20-Tage-Schnitt."""
    name, warmup = "7 Volumen-Signal", 50
    GITTER = [{"f": f} for f in (2.0, 3.0)]
    def vorbereiten(self, d):
        self.d, self.s50, self.s20 = d, ind.sma(d.c, 50), ind.sma(d.c, 20)
        self.vs = ind.sma(d.v, 20) if d.v else None
    def signal(self, i):
        c = self.d.c
        if not self.vs or self.s50[i] is None or self.vs[i - 1] is None:
            return 0.0, None
        if not self.drin:
            ok = self.d.v[i] > self.p["f"] * self.vs[i - 1] and c[i] > c[i - 1] and c[i] > self.s50[i]
            return self.rein(i, c[i] * 0.90) if ok else (0.0, None)
        return self.raus() if c[i] < self.s20[i] else self.halten()

class Marktphase(Basis):
    """9 Marktphasen-Wechsel: Aufwaertstrend -> investiert (Stop 2 ATR unter Einstieg),
    Seitwaerts -> Mean Reversion (Bollinger 2), wild oder Abwaertstrend -> Cash."""
    name, warmup = "9 Marktphasen-Strategie", 60
    GITTER = [{"eff": e} for e in (0.2, 0.3)]
    def vorbereiten(self, d):
        self.d = d
        self.ph = ind.regime(d.c, 30, 0.8, self.p["eff"], d.jahr)
        self.u, self.m, _ = ind.bollinger(d.c, 20, 2.0)
        self.atr = ind.atr(d.h, d.l, d.c)
        self.modus = None
    def signal(self, i):
        c, ph = self.d.c[i], self.ph[i]
        if ph is None or self.u[i] is None or self.atr[i] is None:
            return 0.0, None
        if self.drin:
            if self.modus == "trend":
                return self.raus() if ph in ("trend_ab", "wild") else self.halten()
            return self.raus() if (c > self.m[i] or ph in ("trend_ab", "wild")) else self.halten()
        if ph == "trend_auf":
            self.modus = "trend"
            return self.rein(i, c - 2 * self.atr[i])
        if ph == "seitwaerts" and c < self.u[i]:
            self.modus = "mr"
            return self.rein(i, c * 0.90)
        return 0.0, None

class MehrfachZeitrahmen(Basis):
    """10 Multi-Timeframe (Tag + Woche): Wochentrend (Kurs ueber n-Wochen-Schnitt) UND neues
    20-Tage-Hoch -> Kauf; raus unter dem 20-Tage-Schnitt oder wenn der Wochentrend kippt; Stop 2 ATR.
    (Intraday-Zeitrahmen 1 min bis 4 h: keine ausreichend lange, kostenlose Historie fuer alle Klassen.)"""
    name, warmup = "10 Mehrfach-Zeitrahmen (Woche+Tag)", 200
    GITTER = [{"w": w} for w in (10, 20)]
    def vorbereiten(self, d):
        self.d = d
        tage_je_woche = 7 if d.jahr == 365 else 5
        self.wo = ind.sma(d.c, self.p["w"] * tage_je_woche)
        _, self.hi = ind.donchian(d.c, 20)
        self.s20, self.atr = ind.sma(d.c, 20), ind.atr(d.h, d.l, d.c)
    def signal(self, i):
        c = self.d.c[i]
        if self.wo[i] is None or self.atr[i] is None:
            return 0.0, None
        if not self.drin:
            return self.rein(i, c - 2 * self.atr[i]) if (c > self.wo[i] and c >= self.hi[i]) else (0.0, None)
        return self.raus() if (c < self.s20[i] or c < self.wo[i]) else self.halten()

ALLE = [TrendMix, Momentum, Ausbruch, Ruecksetzer, MittelwertRueckkehr, VolaAusbruch, Volumen, Marktphase,
        MehrfachZeitrahmen]
