"""Nebenkonto (NUR SPIELGELD): eigenes Startkapital, handelt Gold, Aktienmaerkte und Oel mit Trendfolge.
Daten (kostenlos):
  Gold      PAXGUSDT bei Binance (goldgedeckter Token, Tageskerzen mit Hoch/Tief)
  S&P 500   FRED-Reihe SP500    (Index-Schlusskurse, 1 Handelstag verzoegert, keine Dividenden)
  NASDAQ    FRED-Reihe NASDAQ100
  Oel WTI   FRED-Reihe DCOILWTICO (Kassapreis Cushing; auch negative Ausreisser 2020 -> werden ausgefiltert)
Strategie: Trendfolge Trend-Mix 50/100/200, Stop 12 % (beim NASDAQ-100 1992-2026 im Walk-forward bestanden).
Bei FRED gibt es nur Schlusskurse: Stop wird mit dem Schluss geprueft (eher schlechter als echt).
Echt handeln ginge nur ueber einen Broker mit Schnittstelle - hier wird NIE eine Order gesendet."""
import datetime as dt
import requests
import schattenkonto as sk
from kern import strategiebibliothek as sb

FRED = {"SP500": "S&P 500", "NASDAQ100": "NASDAQ-100", "DCOILWTICO": "Oel WTI"}
NAME = "Nebenkonto TrendMix"

def fred(serie):
    r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": serie}, timeout=30)
    r.raise_for_status()
    t, c = [], []
    for z in r.text.strip().splitlines()[1:]:
        d, _, w = z.partition(",")
        try:
            v = float(w)
        except ValueError:
            continue
        if v > 0:
            t.append(d.strip()); c.append(v)
    return {"t": t[-300:], "c": c[-300:]}

def paxg(hole):
    import arena
    return arena.kerzen_laden(hole, "PAXGUSDT")

def tageslauf(st, hole, start_kapital, risiko_prozent, fb, heute=None, kerzen=None):
    heute = heute or dt.date.today().isoformat()
    k = st.setdefault("nebenkonto", sk.neu(start_kapital))
    if kerzen is None:
        kerzen = {}
        for s in FRED:
            try:
                kerzen[s] = fred(s)
            except Exception as x:
                kerzen[s] = None
        try:
            kerzen["PAXGUSDT"] = paxg(hole)
        except Exception:
            kerzen["PAXGUSDT"] = None
    fab = lambda: sb.TrendMix(stop=0.12)
    gold = {"PAXGUSDT": kerzen.pop("PAXGUSDT", None)} if "PAXGUSDT" in kerzen else {}
    tag_vorher = k["tag"]
    sk.tageslauf(k, NAME, {a: v for a, v in kerzen.items() if v}, fab, risiko_prozent, 0.33, 0.001, heute, fb, jahr=252)
    if gold.get("PAXGUSDT"):
        k["tag"] = tag_vorher
        sk.tageslauf(k, NAME, gold, fab, risiko_prozent, 0.33, 0.0015, heute, fb, jahr=365)
    return k

def text(st):
    k = st.get("nebenkonto")
    if not k:
        return ""
    namen = {**FRED, "PAXGUSDT": "Gold"}
    pos = ", ".join(namen.get(a, a) for a in k["pos"]) or "keine"
    return (f"Nebenkonto (Spielgeld: Gold, S&P 500, NASDAQ, Oel): {k['wert']:.2f} ({k['wert'] / k['start'] - 1:+.1%}), "
            f"Positionen: {pos}, Trades: {len(k['trades'])}")
