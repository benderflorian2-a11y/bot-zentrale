"""Phase 7: alle Strategien je Anlageklasse getrennt testen (voller Zeitraum + Walk-forward).
Aufruf: python forschung/strategien_vergleich.py [krypto|etf]   -> forschung/ergebnis_<klasse>.json
Daten: daten/ohlcv/*.csv (Binance, Snapshot bis 09.12.2026), daten/fred_NASDAQ100.csv (Index seit 1986,
nur Schlusskurse, ohne Dividenden = ETF-Ersatz fuer QQQ). Kosten je Seite: Krypto 0,15 %, ETF 0,10 %.
HINWEIS Survivorship-Bias: die Krypto-Auswahl sind Coins, die HEUTE noch gross sind."""
import csv, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kern.backtest import Daten, lauf, kennzahlen, walk_forward
from kern import strategiebibliothek as sb
from kern.datenmanager import kerzen_bereinigen

ORDNER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def krypto(sym):
    z = list(csv.DictReader(open(os.path.join(ORDNER, "daten", "ohlcv", sym + ".csv"))))
    f = lambda k: [float(r[k]) for r in z]
    return Daten([r["datum"] for r in z], f("schluss"), f("open"), f("hoch"), f("tief"), f("volumen_usdt"), 365)

def ndx():
    from kern.anbieter import fred_parsen
    s, _ = kerzen_bereinigen(fred_parsen(open(os.path.join(ORDNER, "daten", "fred_NASDAQ100.csv")).read()))
    return Daten([k["t"] for k in s], [k["c"] for k in s], jahr=252)

def pruefe(name, d, kosten, testjahre):
    out = {}
    a = next(i for i, t in enumerate(d.t) if int(t[:4]) >= max(min(testjahre), int(d.t[0][:4]) + 2))
    w = d.c[a:]; hoch, dd = w[0], 0.0
    for x in w:
        hoch = max(hoch, x); dd = min(dd, x / hoch - 1)
    out["_kaufen_halten_testzeitraum"] = {"ab": d.t[a], "rendite": w[-1] / w[0] - 1, "max_dd": dd}
    for S in [sb.KaufenHalten] + sb.ALLE:
        if S is sb.Volumen and not d.v:
            out[S.name] = {"hinweis": "keine Volumendaten"}
            continue
        voll = kennzahlen(lauf(S(**S.GITTER[0]), d, kosten), d.jahr, d)
        wf = None if S is sb.KaufenHalten else walk_forward(S, S.GITTER, d, kosten, testjahre)
        wf2 = None if S is sb.KaufenHalten else walk_forward(S, S.GITTER, d, kosten * 2, testjahre)
        out[S.name] = {"voll_mit_erstem_parameter": voll, "walk_forward": wf,
                       "walk_forward_doppelte_kosten": None if wf2 is None else
                       {k: wf2[k] for k in ("oos_gesamt", "oos_pf", "bestanden")}}
    return out

if __name__ == "__main__":
    klasse = sys.argv[1] if len(sys.argv) > 1 else "krypto"
    t0 = time.time()
    erg = {}
    if klasse == "krypto":
        for sym in ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "SOLUSDT", "DOGEUSDT", "LTCUSDT"]:
            erg[sym] = pruefe(sym, krypto(sym), 0.15, range(2020, 2027))
            print(sym, f"{time.time() - t0:.0f}s", flush=True)
    else:
        erg["NASDAQ100"] = pruefe("NASDAQ100", ndx(), 0.10, range(1992, 2027))
    json.dump(erg, open(os.path.join(ORDNER, "forschung", f"ergebnis_{klasse}.json"), "w"), indent=1, default=str)
    print(f"fertig in {time.time() - t0:.0f}s")
