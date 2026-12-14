"""Zeitmaschine - wie wahrscheinlich trifft der Kurs zuerst den Stop?  (NUR INFO, handelt nie)
Aufruf:  python zeitmaschine.py            (offene Bot-Position, sonst gedachter Kauf heute)
         python zeitmaschine.py 30         (Blick 30 Tage voraus, Standard 20)

Idee aus day-trader-skill (trader-timemachine): Vergangene Kursbewegungen werden tausendfach neu
zusammengesetzt und ab dem heutigen Kurs abgespielt. Angepasst an Krypto mit TAGESKERZEN:
  - Bausteine sind echte 5-Tage-Bloecke aus der BTC-Geschichte (Block-Bootstrap) - so bleiben
    Crash-Serien und ruhige Phasen zusammen, statt sie zu zerwuerfeln.
  - Innerhalb eines Tages wird zuerst das Tagestief geprueft (Stop zuerst = vorsichtig).
  - Kurssprung unter den Stop: Ausfuehrung zum Eroeffnungskurs (wie im Backtest).
  - Fester Zufallsstartwert -> gleiche Daten, gleiches Ergebnis (reproduzierbar).
Das ist KEINE Vorhersage: es zeigt nur, was passiert waere, wenn sich die Vergangenheit in
zufaelliger Reihenfolge wiederholt. Das Ergebnis aendert keine Order und keine Grenze.
"""
import os, sys, json, random, statistics

ORDNER = os.path.dirname(os.path.abspath(__file__))

def trend_tage(schluss):
    """Index-Menge der Tage, an denen der Vortagesschluss ueber allen drei Durchschnitten (50/100/200) lag -
    also die Lage, in der Strategie v5 voll investiert ist."""
    return {i for i in range(201, len(schluss))
            if all(schluss[i - 1] > sum(schluss[i - n:i]) / n for n in (50, 100, 200))}

def bausteine(kerzen, nur=None):
    """Tageskerzen -> Liste (Eroeffnung, Hoch, Tief, Schluss) jeweils relativ zum Vortagesschluss.
    nur: optionale Index-Menge (z. B. trend_tage) - dann werden nur zusammenhaengende Bloecke aus diesen
    Tagen verwendet, an Luecken aneinandergesetzt (bedingte Zeitmaschine: 'Was passierte frueher in einer aehnlichen Lage?')."""
    s, o, t = kerzen["schluss"], kerzen["open"], kerzen["tief"]
    # Der Daten-Snapshot hat kein Tageshoch -> vorsichtig max(Eroeffnung, Schluss) (Ziel eher zu selten erreicht)
    h = kerzen.get("hoch") or [max(a, b) for a, b in zip(o, s)]
    alle = [(o[i] / s[i - 1], h[i] / s[i - 1], t[i] / s[i - 1], s[i] / s[i - 1]) for i in range(1, len(s))]
    if nur is None:
        return alle
    return [alle[i - 1] for i in sorted(nur)]

def simulieren(tage_rel, preis, stop, tage=20, laeufe=10000, block=5, seed=19, ziel=None):
    """Monte-Carlo-Abspielen. Liefert Wahrscheinlichkeiten und Verteilung des Ergebnisses in %."""
    if not stop or stop >= preis:
        raise ValueError("Stop muss unter dem Kurs liegen")
    rng = random.Random(seed)
    n = len(tage_rel)
    ergebnisse, stop_tage, stop_hit, ziel_hit = [], [], 0, 0
    for _ in range(laeufe):
        p, ende = preis, None
        tag = 0
        while tag < tage and ende is None:
            start = rng.randrange(0, n - block)
            for o, h, l, c in tage_rel[start:start + block]:
                if tag >= tage:
                    break
                tag += 1
                eroeff, hoch, tief, schluss = p * o, p * h, p * l, p * c
                if tief <= stop:                                     # Stop zuerst (vorsichtig)
                    ende = min(stop, eroeff) / preis - 1
                    stop_hit += 1; stop_tage.append(tag)
                    break
                if ziel and hoch >= ziel:
                    ende = ziel / preis - 1
                    ziel_hit += 1
                    break
                p = schluss
        ergebnisse.append(ende if ende is not None else p / preis - 1)
    srt = sorted(ergebnisse)
    q = lambda a: srt[min(len(srt) - 1, int(a * len(srt)))]
    return {"laeufe": laeufe, "tage": tage, "seed": seed, "block": block,
            "p_stop": stop_hit / laeufe, "p_ziel": ziel_hit / laeufe if ziel else None,
            "median_tage_bis_stop": statistics.median(stop_tage) if stop_tage else None,
            "ergebnis_median": q(0.5), "ergebnis_p5": q(0.05), "ergebnis_p95": q(0.95),
            "ergebnis_schnitt": sum(ergebnisse) / laeufe, "schlechtester": srt[0],
            "anteil_im_plus": sum(1 for x in ergebnisse if x > 0) / laeufe}

def text(r, preis, stop, ziel=None):
    z = [f"ZEITMASCHINE - {r['laeufe']:,} abgespielte Verlaeufe ueber {r['tage']} Tage".replace(",", ".")
         + f" (5-Tage-Bloecke aus der Geschichte{', nur Aufwaertstrend-Tage' if r.get('bedingt') else ''}, "
           f"Startwert {r['seed']})",
         f"  Kurs {preis:,.2f} | Stop {stop:,.2f} ({stop / preis - 1:+.1%})" + (f" | Ziel {ziel:,.2f}" if ziel else ""),
         f"  Stop wird getroffen in {r['p_stop']:.0%} der Verlaeufe"
         + (f" (meist nach ~{r['median_tage_bis_stop']:.0f} Tagen)" if r["median_tage_bis_stop"] else "")]
    if r["p_ziel"] is not None:
        z.append(f"  Ziel zuerst in {r['p_ziel']:.0%}")
    z += [f"  Ergebnis nach {r['tage']} Tagen: Median {r['ergebnis_median']:+.1%}, "
          f"90 % der Verlaeufe zwischen {r['ergebnis_p5']:+.1%} und {r['ergebnis_p95']:+.1%}",
          f"  Im Plus: {r['anteil_im_plus']:.0%} | Schlechtester Verlauf {r['schlechtester']:+.1%}"
          + (" (Kurssprung unter den Stop)" if r["schlechtester"] < stop / preis - 1 - 0.001 else ""),
          "  Hinweis: keine Vorhersage - nur die Vergangenheit in zufaelliger Reihenfolge."]
    return "\n".join(z)

if __name__ == "__main__":
    import auswertung
    tage = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    st = json.load(open(os.path.join(ORDNER, "zustand.json"))) if os.path.exists(os.path.join(ORDNER, "zustand.json")) else {}
    k = auswertung.kerzen("BTCUSDT", fest=True)
    preis = k["schluss"][-1]
    ein = (st.get("strategie_zustand") or {}).get("einstieg")
    stop = ein * 0.92 if ein else preis * 0.92
    for bedingt in (False, True):
        r = simulieren(bausteine(k, trend_tage(k["schluss"]) if bedingt else None), preis, stop, tage)
        r["bedingt"] = bedingt
        print(text(r, preis, stop) + "\n")
