"""Geschichts-Zeugnis neu rechnen (in der Cloud automatisch am 1. jedes Monats):  python historie_rechnen.py
Laedt 4-Stunden- und Tageskerzen seit 2018 fuer 30 grosse Coins von Binance (kostenlos, nur Lesen; neuere Coins ab
ihrem Start), laesst jede Strategie-Kombination durchlaufen und schreibt historie_zeugnis.json neu.
Schluessel: 4-Std.-Kombinationen wie bisher, Tageskerzen mit Vorsilbe "1d|"."""
import datetime as dt, json, os, time
import historie as h, marktdaten as md
from kern import strategiebibliothek as sb
import dauer_arena as d

COINS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "SOLUSDT", "TRXUSDT", "LTCUSDT", "LINKUSDT",
         "DOTUSDT", "AVAXUSDT", "ATOMUSDT", "UNIUSDT", "BCHUSDT", "ETCUSDT", "XLMUSDT", "FILUSDT", "NEARUSDT", "AAVEUSDT",
         "ALGOUSDT", "VETUSDT", "APTUSDT", "ARBUSDT", "OPUSDT", "INJUSDT", "SUIUSDT", "HBARUSDT", "ICPUSDT", "SHIBUSDT"]
START = dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc)

def laden(symbol, kerze_std):
    t, jetzt, alle = int(START.timestamp() * 1000), int(time.time() * 1000), []
    while t < jetzt:
        k = md.hole(f"{d.API}/klines", {"symbol": symbol, "interval": "1d" if kerze_std == 24 else f"{kerze_std}h",
                                        "startTime": t, "limit": 1000})
        if not k:
            break
        alle += [x for x in k if x[6] < jetzt]
        t = k[-1][0] + kerze_std * 3600000
    return {"t": [x[0] for x in alle], "o": [float(x[1]) for x in alle], "h": [float(x[2]) for x in alle],
            "l": [float(x[3]) for x in alle], "c": [float(x[4]) for x in alle], "v": [float(x[7]) for x in alle]}

def rechnen(kerzen, kerze_std, vorsilbe=""):
    kombis = {}
    for k in sb.ALLE:
        for p in k.GITTER:
            for seite in ("long", "short"):
                sig = {c: h.signale(k.__name__, p, kz, seite == "short") for c, kz in kerzen.items()}
                for name, extra in d.AUSSTIEGE:
                    tr = []
                    for c, kz in kerzen.items():
                        tr += h.simulieren(kz, sig[c], seite, 3, 2.5, extra.get("tp_r"), bool(extra.get("nachziehen")),
                                           extra.get("sichern"), kerze_std)
                    kombis[vorsilbe + h.schluessel(k.__name__, p, seite, name)] = h.auswerten(tr)
        print(vorsilbe or "4h|", k.__name__, "fertig", flush=True)
    return kombis

def main():
    kombis = {}
    for kerze_std, vorsilbe in ((4, ""), (24, "1d|")):
        kerzen = {}
        for c in COINS:
            try:
                kz = laden(c, kerze_std)
            except Exception as x:
                print(c, "Fehler:", x)
                continue
            if len(kz["c"]) > 300:
                kerzen[c] = kz
        print(f"{len(kerzen)} Coins mit {'Tages' if kerze_std == 24 else '4-Std.'}-Kerzen geladen", flush=True)
        kombis.update(rechnen(kerzen, kerze_std, vorsilbe))
    z = {"stand": f"{START.date()} bis {dt.date.today()}, {len(COINS)} Coins, 4-Std.- und Tageskerzen",
         "kerze_std": 4, "kombis": kombis}
    with open(d.ZEUGNIS_DATEI + ".tmp", "w", encoding="utf-8") as f:
        json.dump(z, f, separators=(",", ":"))
    os.replace(d.ZEUGNIS_DATEI + ".tmp", d.ZEUGNIS_DATEI)
    print("Fertig:", d.ZEUGNIS_DATEI)

if __name__ == "__main__":
    main()
