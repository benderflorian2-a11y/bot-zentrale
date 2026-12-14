"""
Reproduziert die Backtest-Zahlen des Testberichts mit dem festen Daten-Snapshot (Ordner daten/).
Aufruf:  python reproduzieren.py

Kostenmodell (fuer alle Zahlen gleich):
  Kauf:    0,10 % Gebuehr + 0,05 % Schlupf = 0,15 % des gekauften Betrags
  Verkauf: 0,10 % Gebuehr + 0,05 % Schlupf = 0,15 % des verkauften Betrags
  Stop-Ausfuehrung: zum Stop-Kurs, bei Kurssprung darunter zum Eroeffnungskurs, zusaetzlich 0,05 % Schlupf
  Handel erst, wenn sich die Ziel-Position um mind. 10 % der vollen Position aendert.
Signal: nur Tagesschlusskurse bis gestern (kein Blick in die Zukunft).
Parameter: Strategie-Dateien in strategien/ (v5: Durchschnitte 50/100/200 Tage, Stop 8 %).
"""
import hashlib, importlib, os
from auswertung import kerzen, backtest
from validierung import max_dd, pruefe_coin

ORDNER = os.path.dirname(os.path.abspath(__file__))
# Werte, wie sie im Testbericht stehen: (Strategie, Coin, von, bis) -> (Ergebnis-Faktor, groesstes Minus)
BERICHT = {
    ("v5", "BTC", "2018", "2022"): (5.66, -0.45), ("v5", "BTC", "2023", "2026"): (2.99, -0.34),
    ("v5", "ETH", "2018", "2022"): (5.52, -0.52), ("v5", "ETH", "2023", "2026"): (2.03, -0.49),
    ("v4", "BTC", "2018", "2022"): (2.06, -0.32), ("v4", "BTC", "2023", "2026"): (2.26, -0.21),
    ("v4", "ETH", "2018", "2022"): (2.18, -0.33), ("v4", "ETH", "2023", "2026"): (1.95, -0.23),
}
GESAMT = {("v5", "BTC"): 16.9, ("v5", "ETH"): 11.2}

def abschnitt(tage, w, von, bis):
    idx = [i for i, d in enumerate(tage) if von <= str(d.year) <= bis]
    ww = [w[i] for i in idx]
    return ww[-1] / ww[0], max_dd(ww)

def main():
    print("Daten-Snapshot:")
    for c in ("BTC", "ETH"):
        p = os.path.join(ORDNER, "daten", f"{c}USDT_1d.csv")
        print(f"  {c}USDT_1d.csv  sha256 {hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16]}")
    print(f"\n{'Strategie/Coin/Zeitraum':28} {'Bericht':>16} {'jetzt':>16}  Status")
    abw = 0
    for (v, c, a, b), (x_b, dd_b) in BERICHT.items():
        mod = importlib.import_module(f"strategien.{v}")
        k = kerzen(c + "USDT")
        w, _, _ = backtest(mod.ziel, k["schluss"], strategie=mod, tief=k["tief"], oeffnung=k["open"])
        x, dd = abschnitt(k["tage"][205:], w, a, b)
        ok = abs(x - x_b) <= 0.02 * x_b and abs(dd - dd_b) <= 0.015
        abw += not ok
        print(f"{v} {c} {a}-{b:20} {x_b:6.2f}x {dd_b:5.0%}   {x:6.2f}x {dd:5.0%}   {'gleich' if ok else 'ABWEICHUNG'}")
    for (v, c), x_b in GESAMT.items():
        x = pruefe_coin(v, c)["ergebnis"]
        ok = abs(x - x_b) <= 0.02 * x_b
        abw += not ok
        print(f"{v} {c} gesamt seit 2018{'':9} {x_b:6.1f}x         {x:6.1f}x         {'gleich' if ok else 'ABWEICHUNG'}")
    print(f"\n{abw} Abweichung(en) ueber der Toleranz (2 % beim Ergebnis, 1,5 Prozentpunkte beim Minus).")
    return abw

if __name__ == "__main__":
    main()
