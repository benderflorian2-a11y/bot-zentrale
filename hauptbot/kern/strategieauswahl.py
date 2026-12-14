"""Strategieauswahl: welche Strategie darf in welcher Anlageklasse handeln?
Eine Strategie wird fuer eine Klasse FREIGEGEBEN (Papier/Shadow - Echtgeld braucht zusaetzlich freigabe.py),
wenn ALLE Bedingungen erfuellt sind:
  1. Walk-forward bestanden (Gewinn nach Kosten, Profit Factor >= 1,2, >= Haelfte der Testjahre nicht negativ,
     mind. 20 Trades) auf mind. 2/3 der getesteten Assets der Klasse
  2. auch mit DOPPELTEN Kosten bestanden (auf mind. 2/3 der Assets)
  3. Bootstrap: 5-%-Untergrenze des durchschnittlichen Trade-Ergebnisses > 0 (Median ueber die Assets)
  4. nicht von wenigen Trades abhaengig: die 3 besten Trades bringen im Median < 80 % des Gewinns
Keine freigegebene Strategie -> in dieser Klasse wird NICHT gehandelt.
Ergebnisse gelten nur fuer die getesteten Daten; Aktien ohne Kursdaten bleiben gesperrt."""
import json, os, statistics

def bewerten(ergebnis):
    """ergebnis: {asset: {strategie: {...}}} aus forschung/strategien_vergleich.py.
    Rueckgabe: {strategie: {"frei": bool, "gruende": [...], "kennzahlen": {...}}}"""
    strategien = [s for s in next(iter(ergebnis.values())) if not s.startswith("_") and not s.startswith("Kaufen")]
    out = {}
    for s in strategien:
        r = [a[s] for a in ergebnis.values() if "walk_forward" in a.get(s, {}) and a[s]["walk_forward"]]
        if not r:
            out[s] = {"frei": False, "gruende": ["keine Daten (z. B. kein Volumen)"], "kennzahlen": {}}
            continue
        n = len(r)
        ok = sum(x["walk_forward"]["bestanden"] for x in r)
        ok2 = sum(x["walk_forward_doppelte_kosten"]["bestanden"] for x in r)
        ug = [x["walk_forward"]["erwartung_untergrenze_5pct"] for x in r if x["walk_forward"]["erwartung_untergrenze_5pct"] is not None]
        top3 = statistics.median(x["walk_forward"]["top3_anteil_gewinn"] for x in r)
        ug_med = statistics.median(ug) if ug else None
        g = []
        if ok * 3 < n * 2:
            g.append(f"Walk-forward nur auf {ok}/{n} Assets bestanden")
        if ok2 * 3 < n * 2:
            g.append(f"mit doppelten Kosten nur {ok2}/{n}")
        if ug_med is None or ug_med <= 0:
            g.append(f"Bootstrap-Untergrenze nicht positiv ({ug_med})")
        if top3 >= 0.8:
            g.append(f"Gewinn haengt an wenigen Trades (Top-3-Anteil {top3:.0%})")
        out[s] = {"frei": not g, "gruende": g, "kennzahlen": {"assets": n, "wf_bestanden": ok, "wf_doppelte_kosten": ok2,
                                                               "bootstrap_untergrenze_median": ug_med, "top3_median": top3}}
    return out

def schreiben(ordner, klassen_ergebnisse):
    """klassen_ergebnisse: {klasse: ergebnis}. Schreibt freigegebene_strategien.json."""
    d = {k: bewerten(e) for k, e in klassen_ergebnisse.items()}
    d["aktie"] = {"_hinweis": "keine historischen Einzelaktien-Daten (Alpha-Vantage-Schluessel fehlt) - alle gesperrt"}
    with open(os.path.join(ordner, "freigegebene_strategien.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
    return d

def erlaubt(ordner, klasse, strategie):
    p = os.path.join(ordner, "freigegebene_strategien.json")
    if not os.path.exists(p):
        return False
    with open(p, encoding="utf-8") as f:
        d = json.load(f).get(klasse, {})
    return bool(d.get(strategie, {}).get("frei"))
