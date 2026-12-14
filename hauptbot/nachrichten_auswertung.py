"""
Lernsystem fuer Nachrichten - Aufruf:  python nachrichten_auswertung.py
Vergleicht jede gespeicherte Meldung mit Richtung (+/-) mit dem tatsaechlichen BTC-Kurs 24 h spaeter.
  - Trefferquote (Richtung stimmte), durchschnittliche Bewegung, hypothetischer Ertrag nach 0,30 % Kosten
  - Auswertung je Quelle und je Status (bestaetigt / unbestaetigt / Geruecht)
  - Quellen-Gewichte werden NUR vorgeschlagen: berechnet auf den aelteren 70 % der Daten, geprueft auf den
    neueren 30 %. Uebernommen wird nichts automatisch (Schutz vor Overfitting).
Braucht Internet (Binance-Stundenkurse) und mind. einige Wochen gesammelte Meldungen.
"""
import json, os, sys, datetime as dt
from nachrichten.analyse import cluster
from nachrichten.meldung import Meldung

KOSTEN = 0.003            # Kauf + Verkauf je 0,15 %
MIN_TEST = 30

def laden(pfad):
    if not os.path.exists(pfad):
        return []
    with open(pfad, encoding="utf-8") as f:
        roh = [json.loads(z) for z in f if z.strip()]
    felder = ("quelle", "stufe", "titel", "url", "veroeffentlicht", "ereignisdatum", "erfasst", "text")
    return [Meldung(**{k: r.get(k) for k in felder}) for r in roh]

def binance_stunden(symbol="BTCUSDT"):
    import marktdaten as md
    cache = {}
    def preis(t):
        h = int(t.timestamp()) // 3600
        if h not in cache:
            k = md.hole(f"{md.DATEN_API}/klines", {"symbol": symbol, "interval": "1h", "startTime": h * 3_600_000, "limit": 1})
            cache[h] = float(k[0][1]) if k else None
        return cache[h]
    return preis

def auswerten(ereignisse, preis, jetzt=None, horizont_h=24):
    jetzt = jetzt or dt.datetime.now(dt.timezone.utc)
    zeilen = []
    for e in ereignisse:
        if e["richtung"] is None or not e["veroeffentlicht"] or "BTC" not in e["assets"]:
            continue
        t0 = dt.datetime.fromisoformat(e["veroeffentlicht"])
        if t0 + dt.timedelta(hours=horizont_h) > jetzt:
            continue
        p0, p1 = preis(t0 + dt.timedelta(hours=1)), preis(t0 + dt.timedelta(hours=1 + horizont_h))
        if not p0 or not p1:
            continue
        r = p1 / p0 - 1
        zeilen.append({"zeit": e["veroeffentlicht"], "quelle": e["original_quelle"].split(":")[-1], "status": e["status"],
                       "richtung": e["richtung"], "rendite": r, "treffer": (r > 0) == (e["richtung"] > 0),
                       "ertrag_netto": (r - KOSTEN) if e["richtung"] > 0 else None})
    return sorted(zeilen, key=lambda z: z["zeit"])

def kennzahlen(z):
    if not z:
        return "keine Daten"
    ertr = [x["ertrag_netto"] for x in z if x["ertrag_netto"] is not None]
    return (f"n={len(z)}, Trefferquote {sum(x['treffer'] for x in z) / len(z):.0%}, "
            f"mittl. Bewegung in Nachrichtenrichtung {sum(x['rendite'] * x['richtung'] for x in z) / len(z):+.2%}"
            + (f", hypoth. Kauf nach positiver Meldung: {sum(ertr) / len(ertr):+.2%} je Trade nach Kosten" if ertr else ""))

def gewichte_vorschlag(z):
    n = len(z); train, test = z[: int(n * 0.7)], z[int(n * 0.7):]
    if len(test) < MIN_TEST:
        return f"Zu wenig Daten fuer einen Vorschlag ({len(test)} Test-Meldungen, mind. {MIN_TEST})."
    quoten = {}
    for x in train:
        q = quoten.setdefault(x["quelle"], [0, 0]); q[0] += x["treffer"]; q[1] += 1
    gewicht = {k: a / b for k, (a, b) in quoten.items() if b >= 5}
    gute = {k for k, w in gewicht.items() if w > 0.55}
    basis = sum(x["treffer"] for x in test) / len(test)
    gefiltert = [x for x in test if x["quelle"] in gute]
    if len(gefiltert) < 10:
        return f"Kein Vorschlag: zu wenige Test-Meldungen von Quellen mit Trefferquote > 55 % im Training."
    besser = sum(x["treffer"] for x in gefiltert) / len(gefiltert)
    urteil = "VORSCHLAG (nicht uebernommen)" if besser > basis + 0.05 else "Kein Vorteil"
    return (f"{urteil}: Quellen {sorted(gute)} - Trefferquote im Test {besser:.0%} statt {basis:.0%} "
            f"(Training {len(train)}, Test {len(test)} Meldungen).")

if __name__ == "__main__":
    ordner = os.path.dirname(os.path.abspath(__file__))
    ereignisse = cluster(laden(os.path.join(ordner, "nachrichten.jsonl")))
    z = auswerten(ereignisse, binance_stunden())
    print("NACHRICHTEN-AUSWERTUNG (BTC 24 h nach Veroeffentlichung)")
    print("  Gesamt:", kennzahlen(z))
    for st in ("bestaetigt", "unbestaetigt", "geruecht"):
        print(f"  {st:12}:", kennzahlen([x for x in z if x["status"] == st]))
    for q in sorted({x["quelle"] for x in z}):
        print(f"  Quelle {q:14}:", kennzahlen([x for x in z if x["quelle"] == q]))
    print("  " + gewichte_vorschlag(z))
