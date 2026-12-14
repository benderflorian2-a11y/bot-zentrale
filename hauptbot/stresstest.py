"""Stresstests fuer Strategie v5 mit dem echten Bot-Backtest (Kosten, Stop-Simulation, Risiko-Groesse).
Aufruf:  python stresstest.py
Szenarien: echte Krisenjahre (Baerenmaerkte 2018/2022, Corona-Crash 2020, Mai-Crash 2021), kuenstliche
Seitwaertsphase (Hin und Her ohne Trend) und ein kuenstlicher Kurssprung (-30 % ueber Nacht) mitten in
einer Position. Gerechnet wird mit der Positionsgroesse des Bots (Risiko je Trade aus den Einstellungen).
Fehlende/kaputte Kursdaten werden in tests/test_marktdaten.py geprueft (Bot handelt dann nicht).
Ergebnisse sind reproduzierbar (Daten-Snapshot, fester Zufallsstartwert)."""
import json, os, random, importlib
import auswertung as aw
from risiko import max_positionswert

ORDNER = os.path.dirname(os.path.abspath(__file__))
ZEITRAEUME = [("Baerenmarkt 2018", "2018-01-01", "2018-12-31"), ("Corona-Crash 2020", "2020-02-15", "2020-04-30"),
              ("Mai-Crash 2021", "2021-04-15", "2021-07-31"), ("Baerenmarkt 2022", "2022-01-01", "2022-12-31")]

def einst():
    import trend_bot
    pfad = os.path.join(ORDNER, "einstellungen.json")
    e = dict(trend_bot.STANDARD)
    if os.path.exists(pfad):
        e.update(json.load(open(pfad, encoding="utf-8")))
    return e

def lauf(mod, schluss, tief, oeffnung, anteil_max):
    w, a, _ = aw.backtest(mod.ziel, schluss, strategie=mod, tief=tief, oeffnung=oeffnung, anteil_max=anteil_max)
    hoch, dd = w[0], 0.0
    for x in w:
        hoch = max(hoch, x); dd = min(dd, x / hoch - 1)
    return w, a, dd

def ausschnitt(w, a, tage, von, bis):
    idx = [i for i, d in enumerate(tage) if von <= d.isoformat() <= bis]
    seg = [w[i] for i in idx]
    hoch, dd = seg[0], 0.0
    for x in seg:
        hoch = max(hoch, x); dd = min(dd, x / hoch - 1)
    return seg[-1] / seg[0] - 1, dd

def seitwaerts(n=600, start=100.0, seed=7):
    """Kuenstlich: 205 Tage Aufwaertstrend (damit v5 einsteigt), dann Hin und Her um ein Niveau."""
    rng = random.Random(seed)
    s = [start * 1.003 ** i for i in range(205)]
    niveau = s[-1]
    while len(s) < n:
        s.append(max(1, s[-1] * (1 + rng.gauss(0, 0.03)) * 0.98 + niveau * 0.02))   # zieht zum Niveau zurueck
    return s

def main():
    e = einst()
    mod = importlib.import_module(f"strategien.{e['strategie_version']}")
    stop = getattr(mod, "STOP_PROZENT", 0.15)
    anteil = max_positionswert(1.0, e["risiko_pro_trade_prozent"], stop, e["gap_reserve_prozent"])
    budget = e["risiko_pro_trade_prozent"] / 100
    z = [f"STRESSTEST Strategie {e['strategie_version']} - Positionsgroesse {anteil:.1%} des Kapitals "
         f"(Risiko je Trade {e['risiko_pro_trade_prozent']} %), zum Vergleich volle Position", ""]
    for coin in ("BTC", "ETH"):
        k = aw.kerzen(coin + "USDT", fest=True)
        tage = k["tage"][205:]
        wr, ar, _ = lauf(mod, k["schluss"], k["tief"], k["open"], anteil)
        wv, av, _ = lauf(mod, k["schluss"], k["tief"], k["open"], 1.0)
        for name, von, bis in ZEITRAEUME:
            r1, d1 = ausschnitt(wr, ar, tage, von, bis)
            r2, d2 = ausschnitt(wv, av, tage, von, bis)
            idx = [i for i, d in enumerate(tage) if von <= d.isoformat() <= bis]
            markt = k["schluss"][205 + idx[-1]] / k["schluss"][205 + idx[0]] - 1
            z.append(f"{coin} {name:<18} Markt {markt:+5.0%} | Bot {r1:+6.2%} (Minus max {d1:+6.2%}) | "
                     f"volle Position {r2:+5.0%} (Minus max {d2:+4.0%})")
        z.append("")
    s = seitwaerts()
    w, a, dd = lauf(mod, s, [x * 0.97 for x in s], s, anteil)
    w2, _, dd2 = lauf(mod, s, [x * 0.97 for x in s], s, 1.0)
    z.append(f"Seitwaerts (kuenstlich, {len(s) - 205} Tage Hin und Her): Bot {w[-1] - 1:+.2%} (Minus max {dd:+.2%}) | "
             f"volle Position {w2[-1] - 1:+.0%} (Minus max {dd2:+.0%})")
    for sprung in (0.15, 0.30, 0.50):
        verlust = anteil * (sprung + 0.0005)
        z.append(f"Kurssprung -{sprung:.0%} ueber Nacht in voller Position: Verlust {verlust:.2%} des Bot-Kapitals "
                 f"(Risikobudget {budget:.2%}{' - UEBERSCHRITTEN' if verlust > budget else ''}; "
                 f"Notbremse bei {e['notbremse_prozent']} %{' - wuerde ausloesen' if verlust * 100 >= e['notbremse_prozent'] else ''})")
    z.append("Hinweis: Ein Kurssprung UNTER den Stop wird zum Eroeffnungskurs ausgefuehrt. Die Gap-Reserve "
             f"({e['gap_reserve_prozent']} %) deckt Spruenge bis {stop + e['gap_reserve_prozent'] / 100:.0%} ab, groessere nicht.")
    text = "\n".join(z)
    open(os.path.join(ORDNER, "stresstest.txt"), "w", encoding="utf-8").write(text + "\n")
    print(text)

if __name__ == "__main__":
    main()
