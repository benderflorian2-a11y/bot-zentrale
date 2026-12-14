"""Bot-Arena (NUR SPIELGELD): 12 Bots (davon 2 Short-Bots, die auf fallende Kurse setzen) mit verschiedenen Strategien handeln dieselben 8 Coins, jeder mit
eigenem Startkapital. Wer scheitert, 'stirbt' - ein Nachfolger uebernimmt sein Gedaechtnis (Fehlerbuch).

Sterberegel (bewusst nicht nach wenigen Tagen, sonst entscheidet Glueck):
  - groesstes Minus vom Hoechststand -30 % oder schlechter, ODER
  - mindestens 10 abgeschlossene Trades und Profit Factor unter 0,8.
Nachfolger: eine Abwandlung des aktuell besten lebenden Bots (andere Parameter aus der getesteten Auswahl),
die VORHER an der Kursgeschichte BTC+ETH 2018-2026 nach Kosten im Plus sein muss. Er startet mit frischem
Kapital, erbt die Lehren seiner Vorgaenger und meldet sie im Bericht.
Die Arena sendet NIE Orders und aendert nichts am Haupt-Bot."""
import csv, os, datetime as dt
import schattenkonto as sk
from kern import strategiebibliothek as sb
from kern.backtest import Daten, lauf

ORDNER = os.path.dirname(os.path.abspath(__file__))
COINS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "SOLUSDT", "DOGEUSDT", "LTCUSDT"]
KLASSEN = {c.__name__: c for c in sb.ALLE}
START_BOTS = [("TrendMix", {"stop": 0.12}), ("Momentum", {"l": 120}), ("Ausbruch", {"n": 20, "m": 10}),
              ("Ausbruch", {"n": 55, "m": 20}), ("Ruecksetzer", {"rsi": 20}), ("MittelwertRueckkehr", {"k": 2.0}),
              ("VolaAusbruch", {"m": 1.0}), ("Volumen", {"f": 2.0}), ("Marktphase", {"eff": 0.25}),
              ("MehrfachZeitrahmen", {"w": 10}),
              ("TrendMix", {"stop": 0.12}, True), ("Ausbruch", {"n": 20, "m": 10}, True)]   # True = Short-Bot
KOSTEN, MAX_ANTEIL = 0.0015, 0.25

def name_von(b):
    return (("SHORT-" if b.get("short") else "") +
            f"{b['klasse']}({','.join(f'{k}={v}' for k, v in b['p'].items())})#{b['gen']}")

def fabrik(b):
    return lambda: KLASSEN[b["klasse"]](**b["p"])

def kerzen_laden(hole, symbol, anzahl=300):
    roh = hole("https://data-api.binance.vision/api/v3/klines", {"symbol": symbol, "interval": "1d", "limit": anzahl})
    heute = dt.datetime.now(dt.timezone.utc).date().isoformat()
    k = [x for x in roh if dt.datetime.fromtimestamp(x[0] / 1000, dt.timezone.utc).date().isoformat() < heute]
    tag = lambda x: dt.datetime.fromtimestamp(x[0] / 1000, dt.timezone.utc).date().isoformat()
    return {"t": [tag(x) for x in k], "o": [float(x[1]) for x in k], "h": [float(x[2]) for x in k],
            "l": [float(x[3]) for x in k], "c": [float(x[4]) for x in k], "v": [float(x[7]) for x in k]}

def tot(b):
    k = b["konto"]
    tr = k["trades"]
    if k["max_minus"] <= -0.30:
        return "Minus vom Hoechststand -30 % erreicht"
    if len(tr) >= 10:
        gew = sum(t["ergebnis"] for t in tr if t["ergebnis"] > 0)
        verl = -sum(t["ergebnis"] for t in tr if t["ergebnis"] < 0)
        if verl and gew / verl < 0.8:
            return f"Profit Factor {gew / verl:.2f} nach {len(tr)} Trades"
    return None

def historisch_ok(klasse, p, short=False):
    """Vorab-Pruefung eines Nachfolgers auf der Kursgeschichte (Snapshot im Ordner daten/ohlcv)."""
    for sym in ("BTCUSDT", "ETHUSDT"):
        pfad = os.path.join(ORDNER, "daten", "ohlcv", sym + ".csv")
        if not os.path.exists(pfad):
            return False
        with open(pfad, encoding="utf-8") as f:
            z = list(csv.DictReader(f))
        g = lambda s: [float(r[s]) for r in z]
        if short:                                  # Short = Long auf den Kehrwert (Hoch/Tief getauscht)
            d = Daten([r["datum"] for r in z], [1 / x for x in g("schluss")], [1 / x for x in g("open")],
                      [1 / x for x in g("tief")], [1 / x for x in g("hoch")], g("volumen_usdt"), 365)
        else:
            d = Daten([r["datum"] for r in z], g("schluss"), g("open"), g("hoch"), g("tief"), g("volumen_usdt"), 365)
        r = lauf(KLASSEN[klasse](**p), d, 0.15)
        if not r["werte"] or r["werte"][-1] <= 1.0:
            return False
    return True

def nachfolger(a, toter):
    lebend = [b for b in a["bots"] if b is not toter]
    bester = max(lebend, key=lambda b: b["konto"]["wert"]) if lebend else toter
    # Nachfolger bleibt auf seiner Seite (Short-Bot -> Short-Bot), damit beide Richtungen Erfahrung sammeln
    seite = [b for b in lebend if bool(b.get("short")) == bool(toter.get("short"))] or lebend or [toter]
    bester = max(seite, key=lambda b: b["konto"]["wert"])
    short = bool(toter.get("short"))
    vorhanden = {(b["klasse"], tuple(sorted(b["p"].items())), bool(b.get("short"))) for b in lebend}
    kandidaten = [p for p in KLASSEN[bester["klasse"]].GITTER
                  if (bester["klasse"], tuple(sorted(p.items())), short) not in vorhanden] + [bester["p"]]
    for p in kandidaten:
        if historisch_ok(bester["klasse"], p, short):
            return bester["klasse"], dict(p), short
    return bester["klasse"], dict(bester["p"]), short

def tageslauf(st, hole, start_kapital, risiko_prozent, fb, heute=None, kerzen=None):
    heute = heute or dt.date.today().isoformat()
    a = st.setdefault("arena", {"bots": [], "friedhof": [], "generation": 0})
    if not a["bots"]:
        a["bots"] = [{"klasse": k, "p": p, "gen": 1, "geerbt": [], "short": False, "konto": sk.neu(start_kapital)}
                     for k, p, *_ in [e for e in START_BOTS if len(e) == 2]]
        a["generation"] = 1
    if not any(b.get("short") for b in a["bots"]):     # Short-Bots (ab 8.7) zu einer laufenden Arena dazu
        a["bots"] += [{"klasse": k, "p": p, "gen": 1, "geerbt": [], "short": True, "konto": sk.neu(start_kapital)}
                      for k, p, *_ in [e for e in START_BOTS if len(e) == 3]]
    if kerzen is None:
        kerzen = {}
        for c in COINS:
            try:
                kerzen[c] = kerzen_laden(hole, c)
            except Exception:
                kerzen[c] = None
    for b in a["bots"]:
        sk.tageslauf(b["konto"], name_von(b), kerzen, fabrik(b), risiko_prozent, MAX_ANTEIL, KOSTEN, heute, fb,
                     short=bool(b.get("short")))
    for b in list(a["bots"]):
        grund = tot(b)
        if not grund:
            continue
        a["friedhof"].append({"name": name_von(b), "tag": heute, "grund": grund, "endwert": b["konto"]["wert"],
                              "trades": len(b["konto"]["trades"])})
        klasse, p, short = nachfolger(a, b)
        a["generation"] += 1
        ahnen = b["geerbt"] + [name_von(b)]
        neu_ = {"klasse": klasse, "p": p, "gen": a["generation"], "geerbt": ahnen, "short": short,
                "konto": sk.neu(start_kapital)}
        neu_["konto"]["tag"] = heute
        a["bots"][a["bots"].index(b)] = neu_
    return a

def rangliste(a, n=None):
    bots = sorted(a["bots"], key=lambda b: -b["konto"]["wert"])
    z = []
    for i, b in enumerate(bots[:n] if n else bots, 1):
        k = b["konto"]
        z.append(f"{i}. {name_von(b)}: {k['wert']:.0f} ({k['wert'] / k['start'] - 1:+.1%}), {len(k['trades'])} Trades, "
                 f"Minus max {k['max_minus']:.0%}")
    return z

def text(st, fb=None, kurz=True):
    a = st.get("arena")
    if not a:
        return ""
    z = [f"Arena (Spielgeld, {len(a['bots'])} Bots, {len(a['friedhof'])} ausgeschieden):"] + \
        ["  " + x for x in rangliste(a, 3 if kurz else None)]
    if not kurz:
        for f in a["friedhof"][-5:]:
            z.append(f"  ausgeschieden {f['tag']}: {f['name']} ({f['grund']})")
        if fb is not None:
            for b in a["bots"]:
                if b["geerbt"]:
                    l = fb.lehren(b["geerbt"], 2)
                    if l:
                        z.append(f"  {name_von(b)} erbt: " + "; ".join(l))
    return "\n".join(z)
