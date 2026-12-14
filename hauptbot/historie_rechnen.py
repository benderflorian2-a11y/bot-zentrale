"""Geschichts-Zeugnis neu rechnen (optional, z. B. einmal im Monat):  py -3 historie_rechnen.py
Laedt 4-Stunden-Kerzen seit 2021 fuer 8 grosse Coins von Binance (kostenlos, nur Lesen), laesst jede
Strategie-Kombination durchlaufen und schreibt historie_zeugnis.json neu. Dauer: einige Minuten."""
import datetime as dt, json, os, time
import historie as h, marktdaten as md
from kern import strategiebibliothek as sb
import dauer_arena as d

COINS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "LTCUSDT", "LINKUSDT"]

def laden(symbol):
    t, jetzt, alle = int(dt.datetime(2021, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000), int(time.time() * 1000), []
    while t < jetzt:
        k = md.hole(f"{d.API}/klines", {"symbol": symbol, "interval": f"{h.KERZE_STD}h", "startTime": t, "limit": 1000})
        if not k:
            break
        alle += [x for x in k if x[6] < jetzt]
        t = k[-1][0] + h.KERZE_STD * 3600000
    return {"t": [x[0] for x in alle], "o": [float(x[1]) for x in alle], "h": [float(x[2]) for x in alle],
            "l": [float(x[3]) for x in alle], "c": [float(x[4]) for x in alle], "v": [float(x[7]) for x in alle]}

def main():
    kerzen = {}
    for c in COINS:
        kerzen[c] = laden(c)
        print(c, len(kerzen[c]["c"]), "Kerzen", flush=True)
    kombis = {}
    for k in sb.ALLE:
        for p in k.GITTER:
            for seite in ("long", "short"):
                sig = {c: h.signale(k.__name__, p, kz, seite == "short") for c, kz in kerzen.items()}
                for name, extra in d.AUSSTIEGE:
                    tr = []
                    for c, kz in kerzen.items():
                        tr += h.simulieren(kz, sig[c], seite, 3, 2.5, extra.get("tp_r"), bool(extra.get("nachziehen")),
                                           extra.get("sichern"))
                    kombis[h.schluessel(k.__name__, p, seite, name)] = h.auswerten(tr)
        print(k.__name__, "fertig", flush=True)
    z = {"stand": f"2021-01-01 bis {dt.date.today()}, {len(COINS)} Coins, {h.KERZE_STD}-Stunden-Kerzen",
         "kerze_std": h.KERZE_STD, "kombis": kombis}
    with open(d.ZEUGNIS_DATEI + ".tmp", "w", encoding="utf-8") as f:
        json.dump(z, f, separators=(",", ":"))
    os.replace(d.ZEUGNIS_DATEI + ".tmp", d.ZEUGNIS_DATEI)
    print("Fertig:", d.ZEUGNIS_DATEI)

if __name__ == "__main__":
    main()
