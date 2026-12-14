"""
Markt-Scanner (NUR BEOBACHTEN - handelt nie) - Aufruf:  python scanner.py
Durchsucht alle handelbaren USDT-Spot-Paare bei Binance:
  1. Filter Handelsqualitaet: Tagesvolumen >= 20 Mio. USDT, Spread <= 0,10 %, mind. 200 Tage Kurshistorie,
     keine Stablecoins und keine Hebel-Token.
  2. Ausschluss bei Manipulationsverdacht: Tagessprung > 40 % oder Volumen > 5x Durchschnitt mit
     Kurssprung > 20 % in den letzten 30 Tagen.
  3. Bewertung: Trend (wie Strategie v5), relative Staerke zu Bitcoin (90 Tage), Ausbruch auf
     55-Tage-Hoch, Pullback im Aufwaertstrend, ungewoehnliches Volumen.
  4. Chartmuster (aus day-trader-skill): Ausbruch 20-Tage-Hoch, Bullen-Flagge, 20-Tage-Schnitt zurueckerobert,
     ueberverkauft/ueberkauft (RSI 14), Erholung aus ueberverkauft. Muster aendern die Punktzahl NICHT.
Ergebnis: Rangliste in scanner.txt (+ Telegram). Ein auffaelliger Coin ist KEIN Kaufsignal.
"""
import os, json, datetime as dt
from marktdaten import hole, DATEN_API

ORDNER = os.path.dirname(os.path.abspath(__file__))
STABLE = {"USDC", "FDUSD", "TUSD", "DAI", "USDP", "BUSD", "EUR", "TRY", "BRL", "AEUR", "USDE", "PYUSD", "XUSD", "USD1", "BFUSD", "EURI", "RLUSD", "U", "XAUT", "PAXG"}
MIN_VOLUMEN, MAX_SPREAD = 20_000_000, 0.001

def kandidaten():
    info = hole(f"{DATEN_API}/exchangeInfo", {"permissions": "SPOT"})["symbols"]
    erlaubt = {s["symbol"]: s["baseAsset"] for s in info
               if s["status"] == "TRADING" and s["quoteAsset"] == "USDT" and s.get("isSpotTradingAllowed", True)
               and s["baseAsset"] not in STABLE
               and not any(s["baseAsset"].endswith(x) for x in ("UP", "DOWN", "BULL", "BEAR"))}
    t24 = {t["symbol"]: float(t["quoteVolume"]) for t in hole(f"{DATEN_API}/ticker/24hr", {"type": "MINI"})}
    buch = {b["symbol"]: b for b in hole(f"{DATEN_API}/ticker/bookTicker")}
    liste = []
    for sym, coin in erlaubt.items():
        vol, b = t24.get(sym, 0), buch.get(sym)
        if vol < MIN_VOLUMEN or not b or float(b["bidPrice"]) <= 0:
            continue
        bid, ask = float(b["bidPrice"]), float(b["askPrice"])
        spread = (ask - bid) / ((ask + bid) / 2)
        if spread <= MAX_SPREAD:
            liste.append((sym, coin, vol, spread))
    return sorted(liste, key=lambda x: -x[2])

def tagesdaten(sym):
    k = hole(f"{DATEN_API}/klines", {"symbol": sym, "interval": "1d", "limit": 211})[:-1]
    return [float(x[4]) for x in k], [float(x[7]) for x in k]

def rsi(c, n=14):
    """RSI nach Wilder (None bei zu wenig Daten)."""
    if len(c) < n + 1:
        return None
    d = [b - a for a, b in zip(c, c[1:])]
    auf = sum(max(x, 0) for x in d[:n]) / n
    ab = sum(max(-x, 0) for x in d[:n]) / n
    for x in d[n:]:
        auf = (auf * (n - 1) + max(x, 0)) / n
        ab = (ab * (n - 1) + max(-x, 0)) / n
    return 100.0 if ab == 0 else 100 - 100 / (1 + auf / ab)

def muster(c):
    """Chartmuster auf Tagesschlusskursen (Idee aus day-trader-skill trader-scanner, gleiche Regeln).
    Nur zur Beobachtung - kein Kaufsignal."""
    m = []
    if len(c) < 31:
        return m
    ma20, ma20_vor = sum(c[-20:]) / 20, sum(c[-21:-1]) / 20
    lauf = c[-6] / c[-16] - 1
    spanne5 = (max(c[-5:]) - min(c[-5:])) / c[-1]
    r, r_vor = rsi(c), rsi(c[:-1])
    if c[-1] > max(c[-21:-1]):
        m.append("Ausbruch 20-Tage-Hoch")
    if lauf > 0.10 and spanne5 < 0.05:
        m.append("Bullen-Flagge")
    if c[-2] < ma20_vor and c[-1] > ma20:
        m.append("20-Tage-Schnitt zurueckerobert")
    if r is not None and r < 30:
        m.append(f"ueberverkauft (RSI {r:.0f})")
    elif r_vor is not None and r_vor < 30 and c[-1] > c[-2]:
        m.append("Erholung aus ueberverkauft")
    if r is not None and r > 80:
        m.append(f"ueberkauft (RSI {r:.0f})")
    return m

def bewerten(schluss, volumen, btc_90):
    jetzt = schluss[-1]
    trend = sum(jetzt > sum(schluss[-n:]) / n for n in (50, 100, 200)) / 3
    perf90 = jetzt / schluss[-91] - 1
    rel = perf90 - btc_90
    sprung = max(abs(b / a - 1) for a, b in zip(schluss[-31:], schluss[-30:]))
    vol_avg = sum(volumen[-31:-1]) / 30
    vol_x = volumen[-1] / vol_avg if vol_avg else 0
    verdacht = sprung > 0.4 or any(volumen[-i] > 5 * vol_avg and abs(schluss[-i] / schluss[-i - 1] - 1) > 0.2
                                   for i in range(1, 30))
    merkmale = []
    if jetzt >= max(schluss[-55:]):
        merkmale.append("Ausbruch 55-Tage-Hoch")
    if trend == 1 and jetzt < max(schluss[-20:]) * 0.9:
        merkmale.append("Pullback im Aufwaertstrend")
    if vol_x > 3:
        merkmale.append(f"Volumen {vol_x:.1f}x")
    merkmale += [x for x in muster(schluss) if x != "Ausbruch 20-Tage-Hoch" or "Ausbruch 55-Tage-Hoch" not in merkmale]
    punkte = trend * 50 + max(-25, min(25, rel * 50)) + (10 if "Ausbruch 55-Tage-Hoch" in merkmale else 0)
    return {"punkte": punkte, "trend": trend, "rel": rel, "perf90": perf90, "merkmale": merkmale, "verdacht": verdacht}

def scan(max_coins=60):
    liste = kandidaten()[:max_coins]
    btc, _ = tagesdaten("BTCUSDT")
    btc_90 = btc[-1] / btc[-91] - 1
    ergebnisse, ausgeschlossen = [], []
    for sym, coin, vol, spread in liste:
        try:
            s, v = tagesdaten(sym)
        except Exception:
            continue
        if len(s) < 205:
            ausgeschlossen.append(f"{coin} (zu neu)"); continue
        b = bewerten(s, v, btc_90)
        if b["verdacht"]:
            ausgeschlossen.append(f"{coin} (Manipulationsverdacht)"); continue
        ergebnisse.append({"coin": coin, "volumen": vol, "spread": spread, **b})
    ergebnisse.sort(key=lambda x: -x["punkte"])
    zeilen = [f"MARKT-SCANNER {dt.datetime.now():%d.%m.%Y %H:%M} - {len(liste)} Coins geprueft, NUR BEOBACHTUNG",
              f"Bitcoin 90 Tage: {btc_90:+.0%}", ""]
    for i, r in enumerate(ergebnisse[:10], 1):
        zeilen.append(f"{i:2}. {r['coin']:<8} Punkte {r['punkte']:5.1f} | Trend {r['trend']:.0%} | 90 Tage {r['perf90']:+.0%} "
                      f"(zu BTC {r['rel']:+.0%}) | Vol. {r['volumen'] / 1e6:,.0f} Mio. | Spread {r['spread']:.3%}"
                      + (f" | {', '.join(r['merkmale'])}" if r["merkmale"] else ""))
    if ausgeschlossen:
        zeilen += ["", "Ausgeschlossen: " + ", ".join(ausgeschlossen)]
    zeilen += ["", "Hinweis: Auffaellig heisst nicht kaufen. Der Bot handelt nur seine getestete Strategie."]
    return "\n".join(zeilen)

if __name__ == "__main__":
    text = scan()
    print(text)
    with open(os.path.join(ORDNER, "scanner.txt"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    pfad = os.path.join(ORDNER, "einstellungen.json")
    if os.path.exists(pfad):
        from trend_bot import telegram
        telegram(json.load(open(pfad, encoding="utf-8")), text[:3900])
