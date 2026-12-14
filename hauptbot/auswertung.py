"""
Auswertung - Aufruf:  python auswertung.py
1) Automatischer Strategievergleich: alle Versionen im Ordner strategien/ im Backtest (BTC + ETH,
   2018-2022 und 2023-heute getrennt, mit Gebuehren und Schlupf).
2) Marktphasen-Analyse: in welchen Phasen (Aufwaerts, Abwaerts, Seitwaerts, Wild) entstehen Gewinne/Verluste.
3) Jahreswerte und Gebuehrenanteil.
4) Eigene Bot-Ergebnisse aus konto_verlauf.csv und trades.csv (ab 30 Tagen), mit Vergleich zum Backtest.
"""
import os, importlib, datetime as dt
from marktdaten import hole, DATEN_API
from kennzahlen import kennzahlen, text
import journal

ORDNER = os.path.dirname(os.path.abspath(__file__))
KOSTEN = 0.0015          # 0,1 % Gebuehr + 0,05 % Schlupf je gehandeltem Betrag
SCHWELLE = 0.10

def tageskerzen(symbol, start="2017-08-01"):
    """Tage, Eroeffnung, Tief, Schluss - fuer Backtests mit Stop-Loss im Tagesverlauf."""
    ms = int(dt.datetime.fromisoformat(start).timestamp() * 1000)
    alle = []
    while True:
        k = hole(f"{DATEN_API}/klines", {"symbol": symbol, "interval": "1d", "startTime": ms, "limit": 1000})
        if not k:
            break
        alle += k
        ms = k[-1][0] + 1
        if len(k) < 1000:
            break
    alle = alle[:-1]
    return {"tage": [dt.date.fromtimestamp(x[0] / 1000) for x in alle], "open": [float(x[1]) for x in alle],
            "tief": [float(x[3]) for x in alle], "schluss": [float(x[4]) for x in alle]}

def tageskurse(symbol, start="2017-08-01"):
    k = tageskerzen(symbol, start)
    return k["tage"], k["schluss"]

def versionen():
    return sorted(f[:-3] for f in os.listdir(os.path.join(ORDNER, "strategien"))
                  if f.startswith("v") and f.endswith(".py"))

def snapshot(symbol):
    """Fester Datenstand fuer reproduzierbare Tests (Ordner daten/). None, wenn keiner vorhanden."""
    import csv
    pfad = os.path.join(ORDNER, "daten", f"{symbol}_1d.csv")
    if not os.path.exists(pfad):
        return None
    with open(pfad, encoding="utf-8") as f:
        z = list(csv.DictReader(f))
    return {"tage": [dt.date.fromisoformat(r["datum"]) for r in z], "open": [float(r["open"]) for r in z],
            "tief": [float(r["tief"]) for r in z], "schluss": [float(r["schluss"]) for r in z]}

def kerzen(symbol, fest=True):
    """fest=True: Daten-Snapshot (reproduzierbar); sonst frisch von Binance."""
    return (snapshot(symbol) if fest else None) or tageskerzen(symbol)

def backtest(ziel_fn, kurse, kosten=KOSTEN, strategie=None, tief=None, oeffnung=None, anteil_max=1.0):
    """Rechnet eine Strategie Tag fuer Tag nach - mit genau dem Code, den der Bot live nutzt.
    Mit strategie+tief+oeffnung wird auch ihr Stop-Loss im Tagesverlauf nachgespielt
    (Ausfuehrung zum Stop-Kurs, bei Kurssprung darunter zum Eroeffnungskurs, plus 0,05 % Schlupf).
    KOSTENMODELL: je Kauf und je Verkauf 0,10 % Gebuehr + 0,05 % Schlupf = 0,15 % des gehandelten Betrags;
    Stop-Ausfuehrungen zusaetzlich 0,05 % Schlupf. anteil_max skaliert die Position wie die
    Risiko-Positionsgroesse des Bots (z. B. 0,025 = 2,5 % des Kapitals bei vollem Signal)."""
    konto, anteil, z = 1.0, 0.0, {}
    werte, anteile, gebuehren = [], [], 0.0
    stop_fn = getattr(strategie, "stoppreis", None) if strategie and tief else None
    for i in range(205, len(kurse)):
        sp = stop_fn(z) if stop_fn and anteil > 0 else None
        if sp and tief[i] <= sp:
            fill = min(sp, oeffnung[i]) * (1 - 0.0005)
            konto *= 1 + anteil * (fill / kurse[i - 1] - 1)
            g = konto * anteil * kosten; konto -= g; gebuehren += g; anteil = 0.0
            strategie.gestoppt(z)
            werte.append(konto); anteile.append(anteil)
            continue
        konto *= 1 + anteil * (kurse[i] / kurse[i - 1] - 1)
        ziel, _ = ziel_fn(kurse[i - 205:i], z)          # nur Kurse bis gestern
        ziel *= anteil_max
        if abs(ziel - anteil) >= SCHWELLE * anteil_max or (ziel == 0 and anteil > 0):
            g = konto * abs(ziel - anteil) * kosten
            konto -= g; gebuehren += g; anteil = ziel
        werte.append(konto); anteile.append(anteil)
    return werte, anteile, gebuehren

def phase(kurse, i):
    s = kurse[i - 30:i + 1]
    effizienz = abs(s[-1] - s[0]) / sum(abs(b - a) for a, b in zip(s, s[1:]))
    r = [b / a - 1 for a, b in zip(s, s[1:])]
    m = sum(r) / len(r)
    vol = (sum((x - m) ** 2 for x in r) / (len(r) - 1)) ** 0.5 * 365 ** 0.5
    if vol > 0.8:
        return "Wild (Schwankung > 80 %/Jahr)"
    if effizienz < 0.25:
        return "Seitwaerts"
    return "Aufwaertstrend" if s[-1] > s[0] else "Abwaertstrend"

def phasen_analyse(kurse, werte, start):
    erg = {}
    for j in range(1, len(werte)):
        ph = phase(kurse, start + j)
        a = erg.setdefault(ph, [0, 1.0])
        a[0] += 1; a[1] *= werte[j] / werte[j - 1]
    return "\n".join(f"  {ph:<32}{n:>5} Tage   Ergebnis {f - 1:+.0%}" for ph, (n, f) in sorted(erg.items()))

def jahreswerte(tage, werte):
    j = {}
    for t, w in zip(tage, werte):
        j.setdefault(t.year, [w, w])[1] = w
    return "  " + "  ".join(f"{y}: {b / a - 1:+.0%}" for y, (a, b) in j.items())

def backtest_bericht():
    for coin in ("BTC", "ETH"):
        k = kerzen(coin + "USDT")
        tage, kurse = k["tage"], k["schluss"]
        for v in versionen():
            mod = importlib.import_module(f"strategien.{v}")
            werte, anteile, geb = backtest(mod.ziel, kurse, strategie=mod, tief=k["tief"], oeffnung=k["open"])
            t = tage[205:]
            for von, bis in (("2018-01-01", "2022-12-31"), ("2023-01-01", "2099-12-31")):
                idx = [i for i, x in enumerate(t) if von <= x.isoformat() <= bis]
                w = [werte[i] * 100 / werte[idx[0]] for i in idx]       # auf 100 USDT normiert
                print("\n" + text(f"{coin} - Strategie {v} - {t[idx[0]]} bis {t[idx[-1]]}",
                                  kennzahlen(w, [anteile[i] for i in idx])))
            print(f"  Gebuehren+Schlupf gesamt: {geb / (werte[-1] - 1) if werte[-1] > 1 else float('nan'):.0%} des Gewinns")
            print("  Jahreswerte:\n" + jahreswerte(t, werte))
            print("  Marktphasen:\n" + phasen_analyse(kurse, werte, 205))

def eigene_ergebnisse():
    v = journal.lies(os.path.join(ORDNER, "konto_verlauf.csv"))
    t = journal.lies(os.path.join(ORDNER, "trades.csv"))
    if len(v) < 30:
        print(f"\n(Eigene Ergebnisse: erst {len(v)} Tage im Verlauf - Auswertung ab 30 Tagen.)")
        return
    geb = sum(float(x["gebuehr_usdt"]) for x in t)
    print("\n" + text("EIGENE BOT-ERGEBNISSE seit Start",
                      kennzahlen([float(x["konto_usdt"]) for x in v], [float(x["anteil_coin"]) for x in v], geb)))
    abw = [abs(float(x["preis_ausgefuehrt"]) / float(x["preis_erwartet"]) - 1) for x in t if float(x["preis_erwartet"])]
    if abw:
        print(f"  Durchschn. Abweichung Ausfuehrungspreis (Schlupf): {sum(abw) / len(abw):.3%}")

if __name__ == "__main__":
    print("Lade Kursdaten und rechne Backtests ... (1-2 Minuten)")
    backtest_bericht()
    eigene_ergebnisse()
    import json, validierung
    pfad = os.path.join(ORDNER, "einstellungen.json")
    v = json.load(open(pfad, encoding="utf-8")).get("strategie_version", "v5") if os.path.exists(pfad) else "v5"
    print("\n" + validierung.pruefen(v)[0])
