"""Dauer-Arena (NUR SPIELGELD, sendet NIE Orders): 12 Bots handeln STUENDLICH rund um die Uhr die ~20
meistgehandelten Coins von Binance - Long UND Short, mit Hebel wie an einer Futures-Boerse.

Jeder Bot: Strategie aus kern/strategiebibliothek (auf Stundenkerzen), Seite (long/short), Hebel, Risiko je Trade.
  - Start 1.000, Gewinne werden wieder eingesetzt (Groesse nach aktuellem Kontowert). Ziel: 10.000.
  - Stop: stop_atr x ATR(14 Stunden) ab dem echten Einstieg, hoechstens 60 % des Weges bis zur Liquidation.
  - Liquidation: Kurs laeuft 90 %/Hebel gegen die Position -> Einsatz der Position ist weg.
  - Kosten: 0,1 % je Seite (Gebuehr + Schlupf), Finanzierung 0,00125 % je Stunde auf den Hebelbetrag.
  - Einsatz je Position hoechstens 35 % des Kontos; offenes Risiko aller Positionen hoechstens 30 %.
  - Coins: die 30 umsatzstaerksten USDT-Paare (taeglich neu), ohne Stablecoins und Hebel-Token.
Gemeinschafts-Gedaechtnis (alle Bots lernen voneinander): jeder Trade jedes Bots zaehlt fuer Coin + Richtung.
  Waren von den letzten 10 Trades ALLER Bots auf z. B. "SOL short" mind. 7 Verluste, ist SOL short fuer alle
  24 Stunden gesperrt. Gemeinsames Protokoll: dauer_fehlerbuch.jsonl (alle Trades) und dauer_friedhof.txt.
  - Nach Stop/Liquidation auf einem Coin erst wieder rein, wenn das Signal einmal aus war.
Tod: Kontowert unter 10 % des Starts (= 1.000 verspielt). Der Bot schreibt sein Todesprotokoll (Ursache,
haeufigste Fehler) in dauer_friedhof.txt; jeder Trade steht mit Lehre in dauer_fehlerbuch.jsonl.
Nachfolger (lernt aus dem Tod, feste nachvollziehbare Regeln):
  - Strategie des besten lebenden Bots derselben Seite,
  - Hebel eine Stufe niedriger, wenn mind. 1/3 der Verlusttrades Liquidationen waren, sonst Hebel des Besten,
  - Stop 0,5 ATR weiter, wenn mind. die Haelfte der Verluste Fehlausbrueche (Stop nach <= 3 Stunden) waren,
  - erbt die Ahnenreihe und die Lehren."""
import datetime as dt, os
import historie
import schattenkonto as sk
from kern import strategiebibliothek as sb
from kern import indikatoren as ind

API = "https://data-api.binance.vision/api/v3"
ANZAHL_COINS, KERZEN, KERZE_STD = 30, 500, 4                  # 4-Stunden-Kerzen (Geschichtstest: 1h verliert)
KOSTEN, FINANZ_KERZE = 0.001, 0.0000125 * KERZE_STD
MAX_OFFEN, MAX_EINSATZ, TOD_ANTEIL, ZIEL = 0.30, 0.35, 0.10, 10000.0
GEMEINSAM_N, GEMEINSAM_VERLUSTE, SPERRE_STUNDEN = 10, 7, 24
HEBEL_STUFEN = [1, 2, 3, 5, 10]
KLASSEN = {c.__name__: c for c in sb.ALLE}
NAMEN = ["Wolf", "Kobra", "Falke", "Hai", "Fuchs", "Adler", "Tiger", "Luchs", "Puma", "Orca", "Viper", "Rabe",
         "Skorpion", "Panther", "Bison", "Jaguar", "Mamba", "Kondor", "Barrakuda", "Grizzly", "Gepard", "Python",
         "Habicht", "Dachs", "Leopard", "Piranha", "Uhu", "Taipan", "Marder", "Kojote", "Wiesel", "Stier",
         "Elch", "Luchs", "Otter", "Waran", "Schakal", "Sperber", "Bussard", "Hornisse", "Tarantel", "Krake",
         "Rochen", "Muraene", "Dingo", "Puma", "Ozelot", "Lemur", "Kaiman", "Gorilla", "Nashorn", "Bueffel",
         "Wildkatze", "Steinadler", "Falter", "Specht", "Kranich", "Pelikan", "Albatros", "Flamingo", "Pirol",
         "Hermelin", "Iltis", "Frettchen", "Wisent", "Yak", "Lama", "Zebra", "Okapi", "Tapir", "Gnu", "Impala"]
NAMEN = list(dict.fromkeys(NAMEN))
NICHT = {"USDC", "FDUSD", "TUSD", "USDP", "DAI", "BUSD", "EUR", "AEUR", "USD1", "XUSD", "BFUSD", "WBTC", "WBETH",
         "USDE", "EURI", "PYUSD", "RLUSD", "USDS"}
AUSSTIEGE = [("ohne", {}), ("TP2R", {"tp_r": 2.0}), ("Trail", {"nachziehen": True})]

def _start_bots():
    """Studien-Feld: jede Strategie der Bibliothek x Long/Short x 3 Ausstiegsregeln, Parameter je Bot verschieden
    (aus dem GITTER der Strategie) -> 54 Bots mit gleichem Hebel 3x / Risiko 5 %, damit sie vergleichbar sind.
    Dazu 6 "Spieler" mit 10x Hebel und 10 % Risiko."""
    bots = []
    for k in sb.ALLE:
        for seite in ("long", "short"):
            for j, (_, extra) in enumerate(AUSSTIEGE):
                p = k.GITTER[(j + (seite == "short")) % len(k.GITTER)]
                bots.append((k.__name__, p, seite, 3, 5, 2.5, extra))
    for klasse, p in (("Ausbruch", {"n": 20, "m": 10}), ("VolaAusbruch", {"m": 1.0}), ("Momentum", {"l": 60})):
        for seite in ("long", "short"):
            bots.append((klasse, p, seite, 10, 10, 2.0, {"nachziehen": True}))
    return bots

START_BOTS = _start_bots()
FELD_VERSION = 3

def neuer_bot(klasse, p, seite, hebel, risiko, stop_atr, extra=None, gen=1, start=1000.0, ahnen=None, lehren=None):
    return {"klasse": klasse, "p": dict(p), "seite": seite, "hebel": hebel, "risiko": risiko, "stop_atr": stop_atr,
            "tp_r": (extra or {}).get("tp_r"), "nachziehen": bool((extra or {}).get("nachziehen")),
            "gen": gen, "ahnen": ahnen or [], "lehren": lehren or [], "start": float(start), "geld": float(start),
            "pos": {}, "gesperrt": [], "trades": [], "anzahl_trades": 0, "wert": float(start), "hoch": float(start),
            "max_minus": 0.0, "ziel_erreicht": None, "fehler": []}

def ausstieg(b):
    if b.get("tp_r"):
        return f"TP{b['tp_r']:g}R"
    return "Trail" if b.get("nachziehen") else "ohne"

def ausstieg_extra(name):
    if name.startswith("TP"):
        return {"tp_r": float(name[2:-1])}
    return {"nachziehen": True} if name == "Trail" else {}

def technik(b):
    return (f"{'SHORT' if b['seite'] == 'short' else 'LONG'}-{b['klasse']}"
            f"({','.join(f'{k}={v}' for k, v in b['p'].items())}) {ausstieg(b)} {b['hebel']}x #{b['gen']}")

def name_von(b):
    return f"{b['spitzname']} ({technik(b)})" if b.get("spitzname") else technik(b)

def namen_vergeben(a):
    """Jeder Bot bekommt einen Spitznamen; ein Nachfolger heisst neu (sein Vorgaenger steht in 'ahnen')."""
    benutzt = {b.get("spitzname") for b in a["bots"]} | {t.get("spitzname") for t in a.get("friedhof", [])}
    for b in a["bots"]:
        if b.get("spitzname"):
            continue
        frei = [n for n in NAMEN if n not in benutzt]
        b["spitzname"] = frei[0] if frei else f"{NAMEN[len(benutzt) % len(NAMEN)]} {len(benutzt) // len(NAMEN) + 1}"
        benutzt.add(b["spitzname"])

# ---------- Daten ----------
def coins_waehlen(hole):
    roh = hole(f"{API}/ticker/24hr", {"type": "MINI"})
    kand = [x for x in roh if x["symbol"].endswith("USDT")]
    gut = []
    for x in sorted(kand, key=lambda x: -float(x.get("quoteVolume") or 0)):
        basis = x["symbol"][:-4]
        hoch, tief = float(x.get("highPrice") or 0), float(x.get("lowPrice") or 0)
        if basis in NICHT or basis.endswith(("UP", "DOWN", "BULL", "BEAR")) or tief <= 0 or hoch / tief < 1.005:
            continue
        gut.append(x["symbol"])
        if len(gut) == ANZAHL_COINS:
            break
    return gut

def kerzen_laden(hole, symbol, jetzt_ms):
    roh = hole(f"{API}/klines", {"symbol": symbol, "interval": f"{KERZE_STD}h", "limit": KERZEN})
    k = [x for x in roh if x[6] < jetzt_ms]                       # nur abgeschlossene Kerzen
    zeit = lambda x: dt.datetime.fromtimestamp(x[0] / 1000, dt.timezone.utc).strftime("%Y-%m-%d %H:00")
    return {"t": [zeit(x) for x in k], "o": [float(x[1]) for x in k], "h": [float(x[2]) for x in k],
            "l": [float(x[3]) for x in k], "c": [float(x[4]) for x in k], "v": [float(x[7]) for x in k]}

# ---------- Rechnung ----------
def wert_pos(p, preis):
    """Einsatz + Gewinn/Verlust auf den Hebelbetrag, nie unter 0."""
    r = preis / p["einstieg"] - 1 if p["seite"] == "long" else 1 - preis / p["einstieg"]
    return max(0.0, p["einsatz"] + p["einsatz"] * p["hebel"] * r)

def wert(b):
    return b["geld"] + sum(wert_pos(p, p["letzter"]) for p in b["pos"].values())

def schliessen(b, asset, preis, grund, zeit, fb):
    p = b["pos"].pop(asset)
    if grund == "Liquidation":
        rueck = 0.0
    else:
        preis_eff = preis * (1 - KOSTEN) if p["seite"] == "long" else preis * (1 + KOSTEN)
        rueck = wert_pos(p, preis_eff)
    b["geld"] += rueck
    ergebnis = rueck / p["einsatz"] - 1                           # bezogen auf den Einsatz (mit Hebel)
    t = {"tag": zeit, "einstieg": p["einstieg"], "ausstieg": preis, "ergebnis": ergebnis, "short": p["seite"] == "short",
         "grund": grund, "tage": p["stunden"] // KERZE_STD, "anstieg_vorher": p["anstieg_vorher"], "hebel": p["hebel"],
         "gewinn": round(rueck - p["einsatz"], 2)}
    b["trades"] = (b["trades"] + [{"asset": asset, **t}])[-200:]
    b["anzahl_trades"] += 1
    if grund in ("Stop", "Liquidation") and asset not in b["gesperrt"]:
        b["gesperrt"].append(asset)
    if fb is not None:
        fb.eintragen(name_von(b), asset, t)

def stunden_pruefen(b, asset, kz, fb):
    """Neue Stunden seit dem letzten Lauf: Finanzierung, Stop, Liquidation (mit Hoch/Tief der Kerze)."""
    p = b["pos"][asset]
    for i, t in enumerate(kz["t"]):
        if t <= p["seit"]:
            continue
        p["stunden"] += KERZE_STD
        b["geld"] -= p["einsatz"] * p["hebel"] * FINANZ_KERZE
        o, h, l = kz["o"][i], kz["h"][i], kz["l"][i]
        if p["seite"] == "long" and l <= p["stop"]:          # Stop liegt immer vor der Liquidation;
            fill = min(o, p["stop"])                           # nur eine Kurs-Luecke kann darueber springen
            return schliessen(b, asset, fill, "Liquidation" if fill <= p["liq"] else "Stop", t, fb)
        if p["seite"] == "short" and h >= p["stop"]:
            fill = max(o, p["stop"])
            return schliessen(b, asset, fill, "Liquidation" if fill >= p["liq"] else "Stop", t, fb)
        r, c0, lang = p.get("r"), p.get("c0"), p["seite"] == "long"
        if r and c0 and b.get("tp_r"):                         # Gewinnmitnahme bei tp_r x Risiko-Abstand
            ziel = c0 * (1 + b["tp_r"] * r) if lang else c0 * (1 - b["tp_r"] * r)
            if (lang and h >= ziel) or (not lang and l <= ziel):
                fill = max(o, ziel) if lang else min(o, ziel)
                return schliessen(b, asset, fill, "Gewinnmitnahme", t, fb)
        if r and c0 and b.get("nachziehen"):                   # ab +1R: Stop zieht im Abstand 1R hinterher
            if lang and h >= c0 * (1 + r):
                p["stop"] = max(p["stop"], h * (1 - r))
            elif not lang and l <= c0 * (1 - r):
                p["stop"] = min(p["stop"], l * (1 + r))
        p["letzter"] = kz["c"][i]
    p["seit"] = kz["t"][-1]

def offenes_risiko(b):
    return sum(p["risiko_betrag"] for p in b["pos"].values())

def einsteigen(b, asset, kz, w):
    c, atr = kz["c"][-1], ind.atr(kz["h"], kz["l"], kz["c"])[-1]
    if not atr:
        return
    liq_abstand = 0.9 / b["hebel"]
    abstand = min(b["stop_atr"] * atr / c, 0.6 * liq_abstand)
    risiko_betrag = w * b["risiko"] / 100
    if offenes_risiko(b) + risiko_betrag > MAX_OFFEN * w:
        return
    hebelbetrag = risiko_betrag / (abstand + 2 * KOSTEN)
    einsatz = min(hebelbetrag / b["hebel"], w * MAX_EINSATZ, b["geld"] / (1 + KOSTEN * b["hebel"]))
    if einsatz < 5:
        return
    long = b["seite"] == "long"
    einstieg = c * (1 + KOSTEN) if long else c * (1 - KOSTEN)
    ref = min(kz["c"][-20:]) if long else max(kz["c"][-20:])
    b["geld"] -= einsatz
    b["pos"][asset] = {"seite": b["seite"], "hebel": b["hebel"], "einsatz": einsatz, "einstieg": einstieg,
                       "stop": c * (1 - abstand) if long else c * (1 + abstand),
                       "liq": einstieg * (1 - liq_abstand) if long else einstieg * (1 + liq_abstand),
                       "risiko_betrag": einsatz * b["hebel"] * (abstand + 2 * KOSTEN),
                       "seit": kz["t"][-1], "letzter": c, "stunden": 0, "r": abstand, "c0": c,
                       "anstieg_vorher": (c / ref - 1) if long else (ref / c - 1)}

def stundenlauf_bot(b, kerzen, signale, fb, gemeinsam_gesperrt=(), zeugnis=None):
    b["fehler"] = []
    for asset, kz in kerzen.items():
        try:
            if not kz or len(kz["c"]) < 260:
                continue
            if asset in b["pos"]:
                stunden_pruefen(b, asset, kz, fb)
            schluessel = (b["klasse"], tuple(sorted(b["p"].items())), b["seite"], asset)
            if schluessel not in signale:
                signale[schluessel] = sk.signal(lambda: KLASSEN[b["klasse"]](**b["p"]), kz, 365 * 24,
                                                short=b["seite"] == "short")[0]
            drin = signale[schluessel]
            if not drin and asset in b["gesperrt"]:
                b["gesperrt"].remove(asset)
            if asset in b["pos"]:
                b["pos"][asset]["letzter"] = kz["c"][-1]
                if not drin:
                    schliessen(b, asset, kz["c"][-1], "Signal weg", kz["t"][-1], fb)
            elif (drin and asset not in b["gesperrt"] and f"{asset}|{b['seite']}" not in gemeinsam_gesperrt
                  and historie.erlaubt(zeugnis, historie.schluessel(b["klasse"], b["p"], b["seite"], ausstieg(b)),
                                       historie.phase(kz["c"], len(kz["c"]) - 1))):
                einsteigen(b, asset, kz, wert(b))
        except Exception as x:
            b["fehler"].append(f"{asset}: {x}")
    b["wert"] = wert(b)
    b["hoch"] = max(b["hoch"], b["wert"])
    b["max_minus"] = min(b["max_minus"], b["wert"] / b["hoch"] - 1)

# ---------- Tod und Nachfolger ----------
def todesursache(b):
    verluste = [t for t in b["trades"] if t["ergebnis"] < 0]
    liq = sum(1 for t in verluste if t["grund"] == "Liquidation")
    fehl = sum(1 for t in verluste if t["grund"] == "Stop" and t["tage"] <= 3)
    return verluste, liq, fehl

def nachfolger(a, toter, gen):
    lebend = [b for b in a["bots"] if b is not toter]
    seite = [b for b in lebend if b["seite"] == toter["seite"]] or [toter]
    bester = max(seite, key=lambda b: b["wert"])
    verluste, liq, fehl = todesursache(toter)
    hebel, stop_atr, lehren = bester["hebel"], bester["stop_atr"], list(toter["lehren"])
    if verluste and liq * 3 >= len(verluste):
        i = HEBEL_STUFEN.index(toter["hebel"]) if toter["hebel"] in HEBEL_STUFEN else 1
        hebel = HEBEL_STUFEN[max(0, i - 1)]
        lehren.append(f"{liq} von {len(verluste)} Verlusten waren Liquidationen -> Hebel auf {hebel}x")
    if verluste and fehl * 2 >= len(verluste):
        stop_atr = min(4.0, toter["stop_atr"] + 0.5)
        lehren.append(f"{fehl} von {len(verluste)} Verlusten waren Fehlausbrueche -> Stop {stop_atr} ATR")
    # Feld vielfaeltig halten: Strategie des Besten, aber eine Parameter-/Ausstiegs-Kombination, die noch kein
    # lebender Bot spielt (sonst wuerden am Ende alle dasselbe handeln und das Studium der Strategien endet).
    belegt = {(b["klasse"], tuple(sorted(b["p"].items())), b["seite"], ausstieg(b)) for b in lebend}
    wahl_p, wahl_a = bester["p"], ausstieg(bester)
    for p in KLASSEN[bester["klasse"]].GITTER:
        frei = [n for n, _ in AUSSTIEGE if (bester["klasse"], tuple(sorted(p.items())), toter["seite"], n) not in belegt]
        if frei:
            wahl_p, wahl_a = p, (wahl_a if wahl_a in frei else frei[0])
            break
    if bester is not toter:
        lehren.append(f"Strategie vom besten {toter['seite']}-Bot uebernommen: {bester['klasse']} ({wahl_a})")
    return neuer_bot(bester["klasse"], wahl_p, toter["seite"], hebel, bester["risiko"], stop_atr, ausstieg_extra(wahl_a),
                     gen, toter["start"], toter["ahnen"] + [name_von(toter)], lehren[-6:])

def todesprotokoll(b, zeit, fb):
    verluste, liq, fehl = todesursache(b)
    kat = fb.lehren([name_von(b)], n=3) if fb is not None else []
    return {"name": name_von(b), "zeit": zeit, "endwert": round(b["wert"], 2), "hoch": round(b["hoch"], 2),
            "trades": b["anzahl_trades"], "liquidationen": liq, "fehlausbrueche": fehl,
            "verlusttrades": len(verluste), "fehler": kat}

def feld_mit_geschichte(zeugnis, start=1000.0):
    """Start-Feld; Regeln, die 2021-26 in ALLEN Marktphasen verloren haben, werden durch die besten noch nicht
    vertretenen Kombinationen derselben Richtung ersetzt (sonst saessen diese Bots nur herum)."""
    bots = [neuer_bot(*x, gen=1, start=start) for x in START_BOTS]
    if not zeugnis:
        return bots
    sk_ = lambda b: historie.schluessel(b["klasse"], b["p"], b["seite"], ausstieg(b))
    tot_ueberall = lambda s: not any(historie.erlaubt(zeugnis, s, ph) for ph in ("auf", "ab", "seit"))
    belegt = {sk_(b) for b in bots}
    for i, b in enumerate(bots):
        if not tot_ueberall(sk_(b)):
            continue
        kand = []
        for k in sb.ALLE:
            for p in k.GITTER:
                for name, extra in AUSSTIEGE:
                    s = historie.schluessel(k.__name__, p, b["seite"], name)
                    e = zeugnis.get("kombis", {}).get(s)
                    if e and s not in belegt and not tot_ueberall(s):
                        kand.append((sum(x["summe_r"] for x in e.values()), k.__name__, p, extra, s))
        if kand:
            _, klasse, p, extra, s = max(kand, key=lambda x: x[0])
            neu = neuer_bot(klasse, p, b["seite"], b["hebel"], b["risiko"], b["stop_atr"], extra, gen=1, start=start,
                            lehren=[f"Geschichte: ersetzt {sk_(b)} (2021-26 in allen Phasen im Minus)"])
            belegt.add(s)
            bots[i] = neu
    return bots

ZEUGNIS_DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "historie_zeugnis.json")

def stundenlauf(st, hole, fb, start_kapital=1000.0, kerzen=None, jetzt=None, friedhof_datei=None, zeugnis=False):
    jetzt = jetzt or dt.datetime.now(dt.timezone.utc)
    stunde = jetzt.strftime("%Y-%m-%d %H:00")
    a = st.setdefault("dauer_arena", {"bots": [], "friedhof": [], "generation": 1, "coins": [], "coins_tag": None,
                                      "stunde": None, "laeufe": 0, "ziel": []})
    if a.get("feld") != FELD_VERSION:                          # neues Studien-Feld: alle Bots starten frisch
        a.update({"bots": [], "friedhof": [], "generation": 1, "laeufe": 0, "ziel": [], "stunde": None,
                  "gemeinschaft": {"letzte": {}, "gesperrt_bis": {}, "sperren_gesamt": 0}, "feld": FELD_VERSION})
    if not a["bots"]:
        a["bots"] = feld_mit_geschichte(historie.laden(ZEUGNIS_DATEI) if zeugnis is False else zeugnis, start_kapital)
    namen_vergeben(a)
    if a["stunde"] == stunde:
        return a
    if kerzen is None:
        if a["coins_tag"] != jetzt.date().isoformat() or len(a["coins"]) != ANZAHL_COINS:
            try:
                a["coins"], a["coins_tag"] = coins_waehlen(hole), jetzt.date().isoformat()
            except Exception:
                a["coins"] = a["coins"] or ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT", "DOGEUSDT"]
        ms = int(jetzt.timestamp() * 1000)
        kerzen = {}
        for c in set(a["coins"]) | {x for b in a["bots"] for x in b["pos"]}:
            try:
                kerzen[c] = kerzen_laden(hole, c, ms)
            except Exception:
                kerzen[c] = None
        neueste = max((kz["t"][-1] for kz in kerzen.values() if kz and kz["t"]), default=None)
        if neueste and neueste == a.get("letzte_kerze"):      # noch keine neue 4-Std.-Kerze: nichts zu tun
            a["stunde"] = stunde
            return a
        a["letzte_kerze"] = neueste
    if zeugnis is False:
        zeugnis = historie.laden(ZEUGNIS_DATEI)
    g = a.setdefault("gemeinschaft", {"letzte": {}, "gesperrt_bis": {}, "sperren_gesamt": 0})
    g["gesperrt_bis"] = {k: v for k, v in g["gesperrt_bis"].items() if v > stunde}
    signale = {}
    for b in a["bots"]:
        vorher = b["anzahl_trades"]
        stundenlauf_bot(b, kerzen, signale, fb, set(g["gesperrt_bis"]), zeugnis)
        neu_t = b["trades"][len(b["trades"]) - min(b["anzahl_trades"] - vorher, len(b["trades"])):]
        for t in neu_t:
            schl = f"{t['asset']}|{'short' if t['short'] else 'long'}"
            g["letzte"][schl] = (g["letzte"].get(schl, []) + [round(t["ergebnis"], 4)])[-GEMEINSAM_N:]
            r = g["letzte"][schl]
            if len(r) >= GEMEINSAM_N and sum(1 for x in r if x < 0) >= GEMEINSAM_VERLUSTE and schl not in g["gesperrt_bis"]:
                g["gesperrt_bis"][schl] = (jetzt + dt.timedelta(hours=SPERRE_STUNDEN)).strftime("%Y-%m-%d %H:00")
                g["sperren_gesamt"] += 1
                g["letzte"][schl] = []
        if b["wert"] >= ZIEL and not b["ziel_erreicht"]:
            b["ziel_erreicht"] = stunde
            a["ziel"].append({"name": name_von(b), "zeit": stunde, "wert": round(b["wert"], 2)})
    if fb is not None:
        for asset, kz in kerzen.items():
            if kz:
                fb.nachbetrachten(asset, kz["t"], kz["c"])
    for b in list(a["bots"]):
        if b["wert"] >= TOD_ANTEIL * b["start"]:
            continue
        for asset in list(b["pos"]):                             # Restpositionen zum letzten Kurs schliessen
            schliessen(b, asset, b["pos"][asset]["letzter"], "Tod", stunde, fb)
        b["wert"] = wert(b)
        tp = todesprotokoll(b, stunde, fb)
        tp["spitzname"] = b.get("spitzname")
        a["friedhof"] = (a["friedhof"] + [tp])[-100:]
        a["generation"] += 1
        neu_ = nachfolger(a, b, a["generation"])
        a["bots"][a["bots"].index(b)] = neu_
        namen_vergeben(a)
        neu_["erbe_von"] = b.get("spitzname")
        tp["nachfolger"] = name_von(neu_)
        tp["lehren_weiter"] = neu_["lehren"]
        if friedhof_datei:
            with open(friedhof_datei, "a", encoding="utf-8") as f:
                f.write(f"{stunde} UTC  GESTORBEN: {tp['name']} - Endwert {tp['endwert']:.2f} (Hoch {tp['hoch']:.2f}), "
                        f"{tp['trades']} Trades, {tp['liquidationen']} Liquidationen, {tp['fehlausbrueche']} Fehlausbrueche\n"
                        f"    Fehler: {'; '.join(tp['fehler']) or '-'}\n"
                        f"    Nachfolger: {tp['nachfolger']}\n    Lehren: {'; '.join(neu_['lehren']) or '-'}\n")
    a["stunde"] = stunde
    a["laeufe"] += 1
    return a

def text(st, kurz=True):
    a = st.get("dauer_arena")
    if not a or not a.get("bots"):
        return "Dauer-Arena: noch kein Lauf."
    bots = sorted(a["bots"], key=lambda b: -b["wert"])
    gesamt = sum(b["wert"] for b in bots)
    offen = sum(len(b["pos"]) for b in bots)
    kopf = (f"Dauer-Arena (stuendlich, {len(a['coins'])} Krypto-Coins, long+short, Hebel, Spielgeld): {a['laeufe']} Laeufe, "
            f"{offen} offene Positionen, {len(a['friedhof'])} gestorben. Ziel 10.000 je Bot.")
    zeilen = [kopf]
    for i, b in enumerate(bots[:3] if kurz else bots, 1):
        zeilen.append(f"{i}. {name_von(b)}: {b['wert']:.0f} ({b['wert'] / b['start'] - 1:+.1%}), "
                      f"{b['anzahl_trades']} Trades, {len(b['pos'])} offen")
    g = a.get("gemeinschaft", {})
    if g.get("gesperrt_bis"):
        zeilen.append("Gemeinsam gelernt - gesperrt (zu viele Verluste aller Bots): " +
                      ", ".join(k.replace("USDT|", " ") for k in sorted(g["gesperrt_bis"])))
    if a["ziel"]:
        zeilen.append("ZIEL ERREICHT: " + "; ".join(f"{z['name']} ({z['zeit']})" for z in a["ziel"][-3:]))
    if a["friedhof"] and not kurz:
        zeilen.append("Zuletzt gestorben:")
        zeilen += [f"  {t['zeit']} {t['name']} ({t['trades']} Trades) -> {t['nachfolger']}" for t in a["friedhof"][-3:]]
    return "\n".join(zeilen)
