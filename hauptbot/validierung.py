"""
Statistische Pruefung und Walk-forward-Test.
Aufruf:  python validierung.py [version] [coin]      (Standard: Version und Coin aus einstellungen.json)

Prueft das Abnahmekriterium auf dem festen Daten-Snapshot (Ordner daten/, reproduzierbar):
  1. Bootstrap der Trades: 90-%-Bereich des Erwartungswerts je Trade nach allen Kosten.
     Bestanden, wenn die Untergrenze > 0 und mind. 30 Trades vorliegen.
  2. Rollierender Walk-forward-Test (Out-of-sample): fuer jedes Testjahr 2020-2026 wird der Stop-Abstand
     NUR auf den Jahren davor ausgewaehlt (6/8/10/12 %) und dann auf dem Testjahr angewendet.
     Bestanden, wenn (a) die Summe der Testjahre im Plus ist, (b) der Profit Factor der Test-Trades
     mind. 1,2 betraegt und (c) mind. die Haelfte der Testjahre nicht negativ ist.
  3. Monte-Carlo der Trade-Reihenfolge (groesstes Minus im 95-%-Fall), Block-Bootstrap der Sharpe Ratio,
     Vergleich mit Kaufen & Halten und der 200-Tage-Linie.
Annahmen: Trades werden als voneinander unabhaengig behandelt (Bootstrap); Tagesrenditen in 30-Tage-
Bloecken (erhaelt kurzfristige Abhaengigkeiten). Zufallsstartwert fest = reproduzierbar.
"""
import sys, random, importlib, json, os
from auswertung import kerzen, backtest

MIN_TRADES = 30
STOP_GITTER = (0.06, 0.08, 0.10, 0.12)
TESTJAHRE = range(2020, 2027)

def trades_aus(werte, anteile):
    t, start = [], None
    for i in range(1, len(anteile)):
        if anteile[i - 1] == 0 and anteile[i] > 0:
            start = werte[i - 1]
        if anteile[i - 1] > 0 and anteile[i] == 0 and start:
            t.append(werte[i] / start - 1); start = None
    return t

def sharpe(r):
    m = sum(r) / len(r)
    sd = (sum((x - m) ** 2 for x in r) / (len(r) - 1)) ** 0.5
    return m / sd * 365 ** 0.5 if sd else 0.0

def max_dd(werte):
    hoch, dd = werte[0], 0.0
    for w in werte:
        hoch = max(hoch, w); dd = min(dd, w / hoch - 1)
    return dd

def quantil(liste, q):
    s = sorted(liste)
    return s[min(len(s) - 1, int(q * len(s)))]

def bootstrap_erwartung(t, n=5000, rng=None):
    rng = rng or random.Random(42)
    m = [sum(rng.choice(t) for _ in t) / len(t) for _ in range(n)]
    return quantil(m, 0.05), quantil(m, 0.95), sum(x <= 0 for x in m) / n

def mc_drawdown(t, n=2000, rng=None):
    rng = rng or random.Random(42)
    dds = []
    for _ in range(n):
        w, werte = 1.0, [1.0]
        for x in rng.sample(t, len(t)):
            w *= 1 + x; werte.append(w)
        dds.append(max_dd(werte))
    return quantil(dds, 0.5), quantil(dds, 0.05)

def block_sharpe(r, n=1000, block=30, rng=None):
    rng = rng or random.Random(42)
    res = []
    for _ in range(n):
        s = []
        while len(s) < len(r):
            i = rng.randrange(len(r) - block); s += r[i:i + block]
        res.append(sharpe(s[:len(r)]))
    return quantil(res, 0.05), quantil(res, 0.95)

def laengste_verlustserie(t):
    best = cur = 0
    for x in t:
        cur = cur + 1 if x <= 0 else 0; best = max(best, cur)
    return best

def halten(s, z): return 1.0, ""
def linie200(s, z): return (1.0 if s[-1] > sum(s[-200:]) / 200 else 0.0), ""

def _lauf(mod, k, stop=None):
    if stop is not None and hasattr(mod, "STOP_PROZENT"):
        alt = mod.STOP_PROZENT; mod.STOP_PROZENT = stop
        try:
            return backtest(mod.ziel, k["schluss"], strategie=mod, tief=k["tief"], oeffnung=k["open"])
        finally:
            mod.STOP_PROZENT = alt
    return backtest(mod.ziel, k["schluss"], strategie=mod, tief=k["tief"], oeffnung=k["open"])

def pruefe_coin(version, coin, fest=True):
    """Statistische Pruefung fuer einen Coin. Rueckgabe: dict mit Zahlen und 'bestanden'."""
    mod = importlib.import_module(f"strategien.{version}")
    k = kerzen(coin + "USDT", fest)
    w, a, _ = _lauf(mod, k)
    t = trades_aus(w, a)
    r = [w[i] / w[i - 1] - 1 for i in range(1, len(w))]
    lo, hi, p0 = bootstrap_erwartung(t)
    dd_typ, dd_95 = mc_drawdown(t)
    s_lo, s_hi = block_sharpe(r)
    bench = {}
    for name, fn in (("Kaufen & Halten", halten), ("200-Tage-Linie", linie200)):
        wb, _, _ = backtest(fn, k["schluss"])
        bench[name] = {"ergebnis": wb[-1], "max_dd": max_dd(wb),
                       "sharpe": sharpe([wb[i] / wb[i - 1] - 1 for i in range(1, len(wb))])}
    return {"coin": coin, "version": version, "zeitraum": f"{k['tage'][205]} bis {k['tage'][-1]}",
            "trades": len(t), "erwartung": sum(t) / len(t), "erwartung_90": [lo, hi], "p_kleiner_gleich_0": p0,
            "schlechtester_trade": min(t), "verlustserie": laengste_verlustserie(t), "ergebnis": w[-1],
            "max_dd": max_dd(w), "mc_dd_typisch": dd_typ, "mc_dd_95": dd_95, "sharpe": sharpe(r),
            "sharpe_90": [s_lo, s_hi], "top5_anteil": sum(sorted(t)[-5:]) / sum(x for x in t if x > 0),
            "benchmarks": bench, "bestanden": len(t) >= MIN_TRADES and lo > 0}

def walk_forward(version, coin, fest=True):
    """Rollierender (verankerter) Walk-forward-Test. Rueckgabe: dict mit Jahren und 'bestanden'."""
    mod = importlib.import_module(f"strategien.{version}")
    k = kerzen(coin + "USDT", fest)
    tage = k["tage"][205:]
    laeufe = {s: _lauf(mod, k, s) for s in (STOP_GITTER if hasattr(mod, "STOP_PROZENT") else (None,))}
    def abschnitt(w, a, bed):
        idx = [i for i, d in enumerate(tage) if bed(d)]
        return [w[i] for i in idx], [a[i] for i in idx]
    jahre, kette_w, kette_a, gesamt = [], [], [], 1.0
    for j in TESTJAHRE:
        def note(s):
            w, a = abschnitt(*laeufe[s][:2], lambda d: d.year < j)
            dd = max_dd(w)
            return (w[-1] / w[0] - 1) / abs(dd) if dd else 0
        gewaehlt = max(laeufe, key=note)
        w, a = abschnitt(*laeufe[gewaehlt][:2], lambda d: d.year == j)
        if len(w) < 30:
            continue
        rendite = w[-1] / w[0] - 1
        # Testjahre zu EINER durchgehenden Reihe verbinden, damit Trades ueber den Jahreswechsel zaehlen
        basis = (kette_w[-1] / w[0]) if kette_w else 1.0
        kette_w += [x * basis for x in w]; kette_a += a
        gesamt *= 1 + rendite
        jahre.append({"jahr": j, "stop": gewaehlt, "rendite": rendite, "max_dd": max_dd(w)})
    oos_trades = trades_aus(kette_w, kette_a)
    gew = sum(x for x in oos_trades if x > 0); verl = -sum(x for x in oos_trades if x < 0)
    pf = gew / verl if verl else float("inf")
    nicht_neg = sum(1 for x in jahre if x["rendite"] >= 0)
    return {"coin": coin, "version": version, "jahre": jahre, "oos_gesamt": gesamt - 1, "oos_profit_factor": pf,
            "oos_trades": len(oos_trades), "jahre_nicht_negativ": nicht_neg,
            "bestanden": gesamt > 1 and pf >= 1.2 and nicht_neg * 2 >= len(jahre)}

def text_pruefung(v):
    b = v["benchmarks"]
    z = [f"--- {v['coin']} - Strategie {v['version']} ({v['zeitraum']}, {v['trades']} Trades, nach allen Kosten) ---",
         f"  Erwartungswert je Trade: {v['erwartung']:+.2%} (90-%-Bereich {v['erwartung_90'][0]:+.2%} bis {v['erwartung_90'][1]:+.2%})",
         f"  Wahrscheinlichkeit, dass die echte Erwartung <= 0 ist: {v['p_kleiner_gleich_0']:.1%}",
         f"  Schlechtester Trade: {v['schlechtester_trade']:+.1%} | laengste Verlustserie: {v['verlustserie']} Trades",
         f"  Groesstes Minus: tatsaechlich {v['max_dd']:.0%}, Monte-Carlo typisch {v['mc_dd_typisch']:.0%}, "
         f"schlechter Fall (95 %) {v['mc_dd_95']:.0%}",
         f"  Sharpe Ratio: {v['sharpe']:.2f} (90-%-Bereich {v['sharpe_90'][0]:.2f} bis {v['sharpe_90'][1]:.2f})",
         f"  Anteil der Bruttogewinne aus den 5 besten Trades: {v['top5_anteil']:.0%}"]
    for n, x in b.items():
        z.append(f"  Vergleich {n:15}: {x['ergebnis']:.1f}x (Strategie {v['ergebnis']:.1f}x), Minus {x['max_dd']:.0%}, Sharpe {x['sharpe']:.2f}")
    z.append("  STATISTIK: " + ("BESTANDEN" if v["bestanden"] else "NICHT BESTANDEN"))
    return "\n".join(z)

def text_walk_forward(wf):
    z = [f"--- Walk-forward {wf['coin']} - Strategie {wf['version']} (Auswahl nur auf Vorjahren) ---"]
    for j in wf["jahre"]:
        z.append(f"  {j['jahr']}: Stop {j['stop'] if j['stop'] is None else format(j['stop'], '.0%')} -> "
                 f"{j['rendite']:+.1%}, Minus {j['max_dd']:.0%}")
    z.append(f"  Testjahre gesamt {wf['oos_gesamt']:+.0%}, Profit Factor {wf['oos_profit_factor']:.2f} "
             f"({wf['oos_trades']} Trades), nicht negativ: {wf['jahre_nicht_negativ']} von {len(wf['jahre'])}")
    z.append("  WALK-FORWARD: " + ("BESTANDEN" if wf["bestanden"] else "NICHT BESTANDEN"))
    return "\n".join(z)

def pruefen(version, coins=("BTC", "ETH")):
    """Kompatibel zu auswertung.py: Text + bestanden (alle Coins)."""
    teile, ok = [], True
    for c in coins:
        v, wf = pruefe_coin(version, c), walk_forward(version, c)
        teile += [text_pruefung(v), text_walk_forward(wf)]
        ok = ok and v["bestanden"] and wf["bestanden"]
    return "\n\n".join(teile) + "\n\nHinweis: BTC und ETH wurden gewaehlt, weil es sie heute noch gibt (Survivorship-Bias).", ok

if __name__ == "__main__":
    pfad = os.path.join(os.path.dirname(os.path.abspath(__file__)), "einstellungen.json")
    e = json.load(open(pfad, encoding="utf-8")) if os.path.exists(pfad) else {}
    version = sys.argv[1] if len(sys.argv) > 1 else e.get("strategie_version", "v5")
    coin = sys.argv[2] if len(sys.argv) > 2 else e.get("coin", "BTC")
    print(text_pruefung(pruefe_coin(version, coin)))
    print()
    print(text_walk_forward(walk_forward(version, coin)))
