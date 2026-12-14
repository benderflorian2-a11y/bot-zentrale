"""Anbieter-Adapter fuer Marktdaten - alle liefern das gleiche Kerzenformat {t,o,h,l,c,v} bzw. Kurs-Objekte.
Jeder Abruf laeuft ueber den Datenmanager (Kosten, Limits, Cache, Wiederholungen).

  binance   Krypto, oeffentlich, kostenlos, Echtzeit (data-api.binance.vision)
  fred      US-Indizes (NASDAQ-100 seit 1986, S&P 500 10 Jahre): NUR Schlusskurse, ohne Dividenden,
            Datum = US-Handelstag. Fuer ETF-Forschung als Ersatz (QQQ ~ NASDAQ-100), NICHT fuer Handel.
  alphavantage  Aktien/ETFs Tageskerzen (kostenloser Schluessel, 25 Abrufe/Tag). TIME_SERIES_DAILY ist NICHT
            um Splits/Dividenden bereinigt - Splits erkennt kerzen_pruefen als Sprung (-> Qualitaet schlecht).
"""
import datetime as dt
from .datenmanager import Kurs, kurs_bewerten

BINANCE = "https://data-api.binance.vision/api/v3"

def binance_tageskerzen(dm, symbol, anzahl=500):
    roh = dm.abrufen("binance-public", f"{BINANCE}/klines", {"symbol": symbol, "interval": "1d", "limit": anzahl}, ttl_s=300)
    heute = dt.datetime.now(dt.timezone.utc).date().isoformat()
    k = [{"t": dt.datetime.fromtimestamp(x[0] / 1000, dt.timezone.utc).date().isoformat(), "o": float(x[1]),
          "h": float(x[2]), "l": float(x[3]), "c": float(x[4]), "v": float(x[7])} for x in roh]
    return [x for x in k if x["t"] < heute]              # laufende Tageskerze ist noch nicht fertig

def binance_kurs(dm, symbol, max_alter_s=120):
    b = dm.abrufen("binance-public", f"{BINANCE}/ticker/bookTicker", {"symbol": symbol})
    bid, ask = float(b["bidPrice"]), float(b["askPrice"])
    k = Kurs(symbol, "binance", "Binance Spot", dt.datetime.now(dt.timezone.utc).isoformat(), (bid + ask) / 2,
             "UTC", bid, ask)
    return kurs_bewerten(k, max_alter_s)

def fred_reihe(dm, serie):
    text = dm.abrufen("fred", "https://fred.stlouisfed.org/graph/fredgraph.csv", {"id": serie}, ttl_s=6 * 3600, art="text")
    return fred_parsen(text)

def fred_parsen(text):
    zeilen = text.strip().splitlines()[1:]
    out = []
    for z in zeilen:
        d, _, w = z.partition(",")
        if w.strip() in ("", "."):
            continue                                       # Feiertag/fehlender Wert -> kein Datenpunkt
        out.append({"t": d.strip(), "c": float(w)})
    return out

def alphavantage_tageskerzen(dm, symbol, schluessel, voll=False):
    if not schluessel:
        from .datenmanager import QuelleGesperrt
        raise QuelleGesperrt("Alpha Vantage: kein Schluessel im Tresor (schluessel_einrichten.py alphavantage)")
    d = dm.abrufen("alphavantage", "https://www.alphavantage.co/query",
                   {"function": "TIME_SERIES_DAILY", "symbol": symbol, "outputsize": "full" if voll else "compact",
                    "apikey": schluessel}, ttl_s=12 * 3600)
    return alphavantage_parsen(d)

def alphavantage_parsen(d):
    if "Time Series (Daily)" not in d:
        from .datenmanager import AbrufFehler
        raise AbrufFehler("Alpha Vantage: " + str(d.get("Note") or d.get("Information") or d.get("Error Message") or d)[:200])
    return [{"t": t, "o": float(v["1. open"]), "h": float(v["2. high"]), "l": float(v["3. low"]),
             "c": float(v["4. close"]), "v": float(v["5. volume"])} for t, v in sorted(d["Time Series (Daily)"].items())]
