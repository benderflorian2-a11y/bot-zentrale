"""
Kontrollierte Optimierung - Aufruf:  python optimierung.py
Sucht bessere Einstellungen fuer Strategie v4 - aber NUR ALS VORSCHLAG:
  1. Optimiert wird nur auf 2018-2022 (Trainingsdaten).
  2. Geprueft wird auf 2023-heute (Daten, die die Optimierung nie gesehen hat).
  3. Ein Vorschlag zaehlt nur, wenn er auch dort besser ist UND seine Nachbarwerte aehnlich gut sind
     (sonst ist es Zufall = Overfitting).
Es wird NICHTS automatisch geaendert. Uebernahme nur von Hand als neue Version (z. B. strategien/v5.py),
die dann 30 Tage im Papiermodus laufen muss, bevor sie Echtgeld handeln darf.
"""
import importlib
from auswertung import kerzen, backtest

v4 = importlib.import_module("strategien.v4")

def bewertung(werte):
    """Rendite pro Jahr geteilt durch groesstes Minus (hoeher = besser)."""
    hoch, mdd = werte[0], 0
    for w in werte:
        hoch = max(hoch, w); mdd = min(mdd, w / hoch - 1)
    jahre = len(werte) / 365
    return ((werte[-1] / werte[0]) ** (1 / jahre) - 1) / abs(mdd) if mdd else 0

def mit(tp, zs):
    def fn(schluss, z):
        alt = (v4.TP_SCHWELLE, v4.ZIEL_SCHWANKUNG)
        v4.TP_SCHWELLE, v4.ZIEL_SCHWANKUNG = tp, zs
        try:
            return v4.ziel(schluss, z)
        finally:
            v4.TP_SCHWELLE, v4.ZIEL_SCHWANKUNG = alt
    return fn

if __name__ == "__main__":
    TP, ZS = [0.3, 0.4, 0.5], [0.3, 0.4, 0.5]
    daten = {c: (lambda k: (k["tage"], k["schluss"]))(kerzen(c + "USDT")) for c in ("BTC", "ETH")}
    def score(tp, zs, teil):
        s = []
        for tage, kurse in daten.values():
            werte, _, _ = backtest(mit(tp, zs), kurse)
            t = tage[205:]
            idx = [i for i, x in enumerate(t) if (x.year <= 2022) == (teil == "training")]
            s.append(bewertung([werte[i] for i in idx]))
        return sum(s) / len(s)
    print("Bewertung = Rendite pro Jahr / groesstes Minus (Durchschnitt BTC + ETH)\n")
    print(f"{'TP':>5} {'Bremse':>7} {'Training 18-22':>15} {'Test 23-heute':>14}")
    erg = {}
    for tp in TP:
        for zs in ZS:
            erg[(tp, zs)] = (score(tp, zs, "training"), score(tp, zs, "test"))
            print(f"{tp:>5.0%} {zs:>7.0%} {erg[(tp, zs)][0]:>15.2f} {erg[(tp, zs)][1]:>14.2f}")
    aktuell = (v4.TP_SCHWELLE, v4.ZIEL_SCHWANKUNG)
    bester = max(erg, key=lambda k: erg[k][0])
    nachbarn = [erg[k][0] for k in erg if abs(k[0] - bester[0]) <= 0.1 and abs(k[1] - bester[1]) <= 0.1 and k != bester]
    robust = min(nachbarn) >= erg[bester][0] * 0.8
    print(f"\nAktuell: TP {aktuell[0]:.0%}, Bremse {aktuell[1]:.0%} -> Test {erg[aktuell][1]:.2f}")
    print(f"Bester im Training: TP {bester[0]:.0%}, Bremse {bester[1]:.0%} -> Test {erg[bester][1]:.2f}")
    if bester == aktuell:
        print("ERGEBNIS: Die aktuellen Einstellungen sind bereits die besten. Keine Aenderung noetig.")
    elif erg[bester][1] > erg[aktuell][1] * 1.1 and robust:
        print("VORSCHLAG: Diese Einstellungen sind auch auf ungesehenen Daten besser und stabil.\n"
              "Wenn du sie willst: als neue Version v5 anlegen -> 30 Tage Papiermodus -> dann freigeben.")
    else:
        print("ERGEBNIS: Kein verlaesslicher Vorschlag (auf ungesehenen Daten nicht klar besser oder nicht stabil).\n"
              "Aktuelle Einstellungen beibehalten.")
