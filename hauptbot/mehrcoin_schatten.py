"""Mehr-Coin-Test NUR MIT SPIELGELD: ein Schattenkonto handelt die Ausbruch-Strategie (Donchian 20/10,
Stop 2 ATR) auf mehreren grossen Coins gleichzeitig - mit echten Tageskursen von Binance.
Es sendet NIE eine Order und beeinflusst den Bitcoin-Bot nicht. Zweck: nach 30 Tagen ehrlich vergleichen,
ob mehrere Coins mehr bringen als Bitcoin allein. (Im Backtest 2020-2026 bestand die Strategie den
Walk-forward auf 7 von 8 Coins, war statistisch aber NICHT sicher - deshalb erst als Schattentest.)

Ablauf je Handelslauf (einmal pro Tag):
  1. Stops pruefen: Tagestief seit dem letzten Lauf unter dem Stop -> Verkauf zum Stop (bei Kurssprung
     zum Eroeffnungskurs), minus Gebuehr und Schlupf.
  2. Strategie je Coin auf den letzten 120 abgeschlossenen Tageskerzen: Einstieg bei neuem 20-Tage-Hoch,
     Ausstieg unter dem 10-Tage-Tief.
  3. Positionsgroesse: Risiko je Trade (Prozent des Schattenkontos) bis zum Stop + 2 % Reserve, hoechstens
     25 % des Kontos je Coin, nie mehr als das freie Geld (kein Hebel).
Kosten: 0,15 % je Seite (Gebuehr + Schlupf)."""
import datetime as dt

COINS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "SOLUSDT", "DOGEUSDT", "LTCUSDT"]
KOSTEN = 0.0015
MAX_ANTEIL = 0.25

def kerzen_laden(hole, symbol, anzahl=121):
    """Abgeschlossene Tageskerzen (laufender Tag wird weggelassen)."""
    roh = hole("https://data-api.binance.vision/api/v3/klines", {"symbol": symbol, "interval": "1d", "limit": anzahl})
    heute = dt.datetime.now(dt.timezone.utc).date().isoformat()
    k = [x for x in roh if dt.datetime.fromtimestamp(x[0] / 1000, dt.timezone.utc).date().isoformat() < heute]
    return {"t": [dt.datetime.fromtimestamp(x[0] / 1000, dt.timezone.utc).date().isoformat() for x in k],
            "o": [float(x[1]) for x in k], "h": [float(x[2]) for x in k], "l": [float(x[3]) for x in k],
            "c": [float(x[4]) for x in k]}

def signal(k):
    """(soll_drin, stoppreis_bei_einstieg) nach der Ausbruch-Strategie auf den geladenen Kerzen."""
    from kern.backtest import Daten
    from kern.strategiebibliothek import Ausbruch
    d = Daten(k["t"], k["c"], k["o"], k["h"], k["l"], jahr=365)
    s = Ausbruch(n=20, m=10)
    s.vorbereiten(d)
    ziel, stop = 0.0, None
    for i in range(len(d)):
        ziel, stop = s.signal(i)
    return ziel > 0, stop

def aktualisieren(st, hole, start_kapital, risiko_prozent, preise_jetzt=None, heute=None, kerzen=None):
    """kerzen: optional {symbol: kerzen} (Tests). preise_jetzt: optional {symbol: preis}."""
    heute = heute or dt.date.today().isoformat()
    m = st.setdefault("mehrcoin", {"geld": float(start_kapital), "pos": {}, "tag": None, "trades": [],
                                    "hoch": float(start_kapital), "max_minus": 0.0, "letzter_wert": float(start_kapital)})
    if m["tag"] == heute:
        return m
    fehler = []
    for sym in COINS:
        try:
            k = (kerzen or {}).get(sym) or kerzen_laden(hole, sym)
            if len(k["c"]) < 60:
                continue
            p = (preise_jetzt or {}).get(sym) or k["c"][-1]
            pos = m["pos"].get(sym)
            # 1. Stop seit dem letzten Lauf (Kerzen nach dem Einstiegstag)
            if pos:
                neue = [i for i, t in enumerate(k["t"]) if t > pos["seit"]]
                for i in neue:
                    if k["l"][i] <= pos["stop"]:
                        fill = min(pos["stop"], k["o"][i]) * (1 - KOSTEN)
                        m["geld"] += pos["menge"] * fill
                        m["trades"].append({"coin": sym, "ergebnis": fill / pos["einstieg"] - 1, "grund": "Stop", "tag": k["t"][i]})
                        del m["pos"][sym]
                        pos = None
                        break
            drin, stop = signal(k)
            if pos and not drin:
                erl = p * (1 - KOSTEN)
                m["geld"] += pos["menge"] * erl
                m["trades"].append({"coin": sym, "ergebnis": erl / pos["einstieg"] - 1, "grund": "Signal weg", "tag": heute})
                del m["pos"][sym]
            elif not pos and drin and stop and stop < p:
                wert_konto = m["geld"] + sum(x["menge"] * x["letzter"] for x in m["pos"].values())
                abstand = (p - stop) / p + 0.02
                groesse = min(wert_konto * risiko_prozent / 100 / abstand, wert_konto * MAX_ANTEIL, m["geld"] / (1 + KOSTEN))
                if groesse >= 10:
                    einstieg = p * (1 + KOSTEN)
                    m["pos"][sym] = {"menge": groesse / einstieg, "einstieg": einstieg, "stop": stop, "seit": k["t"][-1], "letzter": p}
                    m["geld"] -= groesse
            if sym in m["pos"]:
                m["pos"][sym]["letzter"] = p
        except Exception as x:
            fehler.append(f"{sym}: {x}")
    wert = m["geld"] + sum(x["menge"] * x["letzter"] for x in m["pos"].values())
    m["letzter_wert"] = wert
    m["hoch"] = max(m["hoch"], wert)
    m["max_minus"] = min(m["max_minus"], wert / m["hoch"] - 1)
    m["tag"] = heute
    m["fehler"] = fehler
    return m

def text(st, start_kapital):
    m = st.get("mehrcoin")
    if not m:
        return ""
    w = m["letzter_wert"]
    pos = ", ".join(s.replace("USDT", "") for s in m["pos"]) or "keine"
    tr = m["trades"]
    gew = sum(1 for t in tr if t["ergebnis"] > 0)
    return (f"Mehr-Coin-Test (nur Spielgeld, {len(COINS)} Coins, Ausbruch): {w:.2f} USDT ({w / start_kapital - 1:+.1%}), "
            f"Positionen: {pos}, abgeschlossene Trades: {len(tr)} ({gew} im Plus), groesstes Minus {m['max_minus']:.1%}")
