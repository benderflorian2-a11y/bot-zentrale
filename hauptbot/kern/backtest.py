"""Backtest-Maschine fuer alle Strategien und Anlageklassen (nur Long, kein Hebel).

Ablauf je Tag i:  1. Stop pruefen (Tagestief; ohne Tief: Schlusskurs) -> Verkauf zum Stop, bei Kurssprung
                     zum Eroeffnungskurs, mit doppeltem Schlupf.
                  2. Signal von GESTERN (berechnet mit Daten bis i-1) wird HEUTE ausgefuehrt: zum Eroeffnungs-
                     kurs, ohne Eroeffnungskurs (nur Schlusskurse, z. B. FRED) erst zum heutigen Schluss.
So kann kein Signal Kurse sehen, die beim Handeln noch nicht bekannt waren (kein Look-ahead).
Kosten: je Seite kosten_prozent (Gebuehr + Spread/Schlupf) auf den gehandelten Betrag.
Positionsgroesse im Backtest: Anteil 0..1 des Kontos (volle Position); die Risiko-Groesse des Bots
skaliert Ergebnis und Drawdown nahezu linear herunter (siehe TESTBERICHT Abschnitt 7).
"""
import math
from .indikatoren import regime as regime_fn

class Daten:
    def __init__(self, t, c, o=None, h=None, l=None, v=None, jahr=365):
        self.t, self.c, self.o, self.h, self.l, self.v, self.jahr = t, c, o, h, l, v, jahr
    def __len__(self):
        return len(self.c)

def lauf(strategie, d, kosten_prozent, start=None, ende=None):
    """strategie: Objekt mit vorbereiten(d) und signal(i) -> (ziel_anteil, stoppreis|None).
    start/ende: Indexbereich fuer die Auswertung (Indikatoren sehen trotzdem nur Vergangenheit)."""
    strategie.vorbereiten(d)
    k = kosten_prozent / 100
    n = len(d)
    a = max(strategie.warmup + 1, start or 0)
    e = min(ende or n, n)
    konto, anteil, stop = 1.0, 0.0, None
    werte, anteile, trades = [], [], []
    einstieg_konto = None
    ziel_gestern, stop_gestern = strategie.signal(a - 1)
    for i in range(a, e):
        vor = d.c[i - 1]
        # 1. Stop
        if anteil > 0 and stop:
            tief = d.l[i] if d.l else d.c[i]
            if tief <= stop:
                er = d.o[i] if d.o else d.c[i]
                fill = (min(stop, er) if d.l else d.c[i]) * (1 - k / 2)
                konto *= 1 + anteil * (fill / vor - 1)
                konto -= konto * anteil * k
                trades.append(konto / einstieg_konto - 1); einstieg_konto = None
                anteil, stop = 0.0, None
                strategie.gestoppt(i)
                werte.append(konto); anteile.append(anteil)
                ziel_gestern, stop_gestern = strategie.signal(i)
                continue
        # 2. Ausfuehrung des gestrigen Signals
        ziel = ziel_gestern
        if d.o:                                   # Handel zum heutigen Eroeffnungskurs
            konto *= 1 + anteil * (d.o[i] / vor - 1)
            basis = d.o[i]
        else:                                     # nur Schlusskurse: alte Position bis heute, Handel zum Schluss
            konto *= 1 + anteil * (d.c[i] / vor - 1)
            basis = d.c[i]
        if abs(ziel - anteil) > 1e-9:
            if anteil == 0 and ziel > 0:
                einstieg_konto = konto
            konto -= konto * abs(ziel - anteil) * k
            if ziel == 0 and einstieg_konto:
                trades.append(konto / einstieg_konto - 1); einstieg_konto = None
            anteil = ziel
        stop = stop_gestern if anteil > 0 else None
        konto *= 1 + anteil * (d.c[i] / basis - 1)
        werte.append(konto); anteile.append(anteil)
        ziel_gestern, stop_gestern = strategie.signal(i)
    if einstieg_konto:
        trades.append(konto / einstieg_konto - 1)
    return {"werte": werte, "anteile": anteile, "trades": trades, "start": a, "ende": e}

def kennzahlen(r, jahr=365, d=None):
    w, t = r["werte"], r["trades"]
    if len(w) < 2:
        return {"trades": 0}
    tr = [w[0] - 1] + [b / a - 1 for a, b in zip(w, w[1:])]
    m = sum(tr) / len(tr)
    sd = math.sqrt(sum((x - m) ** 2 for x in tr) / (len(tr) - 1)) if len(tr) > 1 else 0
    runter = math.sqrt(sum(min(x, 0) ** 2 for x in tr) / len(tr))
    hoch, dd = 1.0, 0.0
    for x in w:
        hoch = max(hoch, x); dd = min(dd, x / hoch - 1)
    gew, verl = [x for x in t if x > 0], [x for x in t if x <= 0]
    jahre = len(w) / jahr
    k = {"netto": w[-1] - 1, "cagr": w[-1] ** (1 / jahre) - 1 if jahre > 0 and w[-1] > 0 else -1,
         "max_dd": dd, "sharpe": m / sd * math.sqrt(jahr) if sd else 0.0,
         "sortino": m / runter * math.sqrt(jahr) if runter else 0.0, "trades": len(t),
         "trefferquote": len(gew) / len(t) if t else 0.0,
         "profit_factor": sum(gew) / -sum(verl) if verl and sum(verl) < 0 else (float("inf") if gew else 0.0),
         "erwartung": sum(t) / len(t) if t else 0.0, "schnitt_gewinn": sum(gew) / len(gew) if gew else 0.0,
         "schnitt_verlust": sum(verl) / len(verl) if verl else 0.0,
         "investiert": sum(1 for a in r["anteile"] if a > 0) / len(r["anteile"])}
    if d is not None:
        ph = regime_fn(d.c, jahr=d.jahr)
        erg = {}
        for j, idx in enumerate(range(r["start"], r["start"] + len(w))):
            p = ph[idx - 1] if idx > 0 else None
            if p is None or j == 0:
                continue
            erg.setdefault(p, [0, 1.0])
            erg[p][0] += 1; erg[p][1] *= w[j] / w[j - 1]
        k["phasen"] = {p: {"tage": n, "ergebnis": f - 1} for p, (n, f) in erg.items()}
    return k

def walk_forward(fabrik, gitter, d, kosten_prozent, testjahre, mindest_trainingsjahre=2):
    """Verankerter Walk-forward: fuer jedes Testjahr werden die Parameter NUR auf Vorjahren gewaehlt
    (Kriterium: Rendite / |Drawdown|), dann im Testjahr unveraendert gehandelt. Testjahre werden zu einer
    durchgehenden Reihe verkettet. Rueckgabe: dict mit Jahresergebnissen und Gesamtkennzahlen."""
    jahre_idx = {}
    for i, t in enumerate(d.t):
        jahre_idx.setdefault(int(str(t)[:4]), []).append(i)
    erstes = min(jahre_idx)
    kette, alle_trades, ergebnisse = [], [], []
    for j in testjahre:
        if j not in jahre_idx or j - erstes < mindest_trainingsjahre:
            continue
        a, e = jahre_idx[j][0], jahre_idx[j][-1] + 1
        def note(p):
            r = lauf(fabrik(**p), d, kosten_prozent, ende=a)
            if len(r["werte"]) < 200:
                return -9
            kz = kennzahlen(r, d.jahr)
            return (r["werte"][-1] - 1) / max(abs(kz["max_dd"]), 0.05)
        bester = max(gitter, key=note)
        r = lauf(fabrik(**bester), d, kosten_prozent, start=a, ende=e)
        basis = kette[-1] if kette else 1.0
        kette += [x * basis for x in r["werte"]]
        alle_trades += r["trades"]
        ergebnisse.append({"jahr": j, "parameter": bester, "rendite": r["werte"][-1] - 1 if r["werte"] else 0.0,
                           "trades": len(r["trades"])})
    gew = sum(x for x in alle_trades if x > 0); verl = -sum(x for x in alle_trades if x < 0)
    pf = gew / verl if verl else (float("inf") if gew else 0.0)
    nicht_neg = sum(1 for x in ergebnisse if x["rendite"] >= 0)
    gesamt = (kette[-1] - 1) if kette else 0.0
    hoch, dd = 1.0, 0.0
    for x in kette:
        hoch = max(hoch, x); dd = min(dd, x / hoch - 1)
    pos = sorted((x for x in alle_trades if x > 0), reverse=True)
    top3 = sum(pos[:3]) / sum(pos) if pos else 0.0
    return {"jahre": ergebnisse, "oos_gesamt": gesamt, "oos_pf": pf, "oos_trades": len(alle_trades),
            "top3_anteil_gewinn": top3, "erwartung_untergrenze_5pct": bootstrap_untergrenze(alle_trades), "oos_start": d.t[jahre_idx[ergebnisse[0]["jahr"]][0]] if ergebnisse else None,
            "oos_max_dd": dd, "jahre_nicht_negativ": nicht_neg,
            "bestanden": bool(ergebnisse) and gesamt > 0 and pf >= 1.2 and nicht_neg * 2 >= len(ergebnisse)
                         and len(alle_trades) >= 20}

def bootstrap_untergrenze(trades, n=2000, seed=42, q=0.05):
    """5-%-Untergrenze des durchschnittlichen Trade-Ergebnisses (Bootstrap, fester Startwert).
    > 0 heisst: auch im unguenstigen Fall bleibt der Erwartungswert nach Kosten positiv."""
    import random
    if len(trades) < 10:
        return None
    rng = random.Random(seed)
    m = sorted(sum(rng.choice(trades) for _ in trades) / len(trades) for _ in range(n))
    return m[int(q * n)]
