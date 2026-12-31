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
import datetime as dt, os, random
import historie
import schattenkonto as sk
from kern import strategiebibliothek as sb
from kern import indikatoren as ind

API = "https://data-api.binance.vision/api/v3"
ANZAHL_COINS, KERZEN, KERZE_STD = 30, 500, 4                  # 4-Stunden-Kerzen (Geschichtstest: 1h verliert)
KOSTEN, FINANZ_KERZE = 0.001, 0.0000125 * KERZE_STD
MAX_OFFEN, MAX_EINSATZ, TOD_ANTEIL, ZIEL = 0.30, 0.35, 0.10, 10000.0   # je Bot: offen + Einsatz bis Risiko %
LABOR_DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "labor_ergebnis.json")
LABOR_ABLOESEN, LABOR_SCHONZEIT_STD = 8, 72        # je neuem Labor-Ergebnis bis zu 8 schwaechste Bots ersetzen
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
AUSSTIEGE = [("ohne", {}), ("TP2R", {"tp_r": 2.0}), ("Sichern", {"sichern": [4, 2]})]
# Geschichte 2021-26 (4-Std.-Kerzen): ohne PF 1,12 | Sichern 4R->2R 1,10 | TP2R 0,97 | Trail 0,90 -> Trail ersetzt.

# 6 "Vollgas"-Bots (Experiment, Florians Wunsch 15.12.): 20 % Risiko je Trade, 10x Hebel. Die Grenze von 30 % offenem
# Risiko gilt weiter -> meist nur eine Position gleichzeitig. 4-5 Verluste in Folge = tot.
VOLLGAS = [(klasse, p, seite, 10, 100, 2.0, {"gruppe": "Vollgas", "offen": 100})
           for klasse, p in (("Ausbruch", {"n": 20, "m": 10}), ("VolaAusbruch", {"m": 1.0}), ("Momentum", {"l": 60}))
           for seite in ("long", "short")]

# 15 Meme-Coin-Bots (Florian 20.12.): handeln NUR Meme-Coins, entwickeln sich untereinander weiter.
MEME_COINS = ["DOGEUSDT", "PEPEUSDT", "PNUTUSDT", "TRUMPUSDT", "SHIBUSDT", "PENGUUSDT", "BONKUSDT", "FLOKIUSDT",
              "WIFUSDT", "NEIROUSDT", "MEMEUSDT", "BOMEUSDT"]
MEME = [(klasse, p, seite, 3, 10, 2.5, {"gruppe": "Meme", "sichern": [4, 2]})
        for klasse, p in (("Ausbruch", {"n": 20, "m": 10}), ("VolaAusbruch", {"m": 1.5}), ("Momentum", {"l": 60}),
                          ("Volumen", {"f": 3.0}), ("Ruecksetzer", {"rsi": 20}), ("TrendMix", {"stop": 0.12}),
                          ("MehrfachZeitrahmen", {"w": 10}))
        for seite in ("long", "short")] + [
       ("VolaAusbruch", {"m": 2.98}, "long", 5, 30, 2.4,                 # "Meme-Rakete": Labor-Sieger-Idee auf Memes
        {"gruppe": "Meme", "tp_r": 3.0, "filter": {"klasse": "MehrfachZeitrahmen", "p": {"w": 25}}, "offen": 60})]
AKTUELLE_COINS = None        # wird je Lauf gesetzt: die 30 normalen Coins

# Florians Regeln seit 22.12.: alle Arena-Bots (ausser Team-Bot) gehen 100 % Risiko, nehmen Gewinn frueh mit
# (bei +1,5 x Stop-Abstand) und sichern ab +1 x Stop-Abstand den Einstieg (Stop knapp ueber Einstand).
# Gewinne bleiben im Konto -> der naechste Trade setzt automatisch das groessere Konto ein (Zinseszins).
# 31.12.: zusaetzlich Gewinn-Ratsche (ab +4 % Kursgewinn bleiben 60 % des besten Standes sicher) und Ziel
# spaetestens bei +12 % Kursbewegung. Test 2018-26 (9 Strategien, Long, 3x): bei jeder Strategie besser,
# Trefferquote ~45 % -> ~55 %, Verlust je Trade 20-35 % kleiner.
ALLE_RISIKO, FRUEH_TP_R, FRUEH_SICHERN, TP_MAX, RATSCHE = 100, 1.5, [1.0, 0.1], 0.12, [0.04, 0.6]

def florian_regeln(b):
    b["ratsche"] = RATSCHE
    if b.get("team"):
        return                                    # Team-Bot behaelt die im Labor gepruefte Einsatzhoehe
    b["tp_max"] = TP_MAX
    b["risiko"], b["offen"] = ALLE_RISIKO, 100
    b["tp_r"] = min(b.get("tp_r") or FRUEH_TP_R, FRUEH_TP_R)
    b["sichern"] = FRUEH_SICHERN

def coin_ok(b, asset):
    """Meme-Bots handeln nur Meme-Coins, alle anderen nur die 30 normalen Coins."""
    if b.get("gruppe") == "Meme":
        return asset in MEME_COINS
    return AKTUELLE_COINS is None or asset in AKTUELLE_COINS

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
            bots.append((klasse, p, seite, 10, 10, 2.0, {"sichern": [4, 2]}))
    for k in sb.ALLE:                                   # 18 Tagesbots: Geschichte zeigt Tageskerzen am staerksten
        for seite in ("long", "short"):
            bots.append((k.__name__, k.GITTER[-1], seite, 3, 5, 2.5, {"kerze": "1d"}))
    # 8 Scalper (Experiment, Florians Wunsch): Stundenkerzen, kurz rein, Gewinn bei 1R mitnehmen, kurz raus.
    # Geschichte warnt: auf Stundenkerzen fressen Kosten fast alles (Profit Factor 0,80) - die Arena prueft es live.
    for klasse, p in (("Ausbruch", {"n": 20, "m": 10}), ("Momentum", {"l": 60}), ("VolaAusbruch", {"m": 1.0}),
                      ("Ruecksetzer", {"rsi": 20})):
        for seite in ("long", "short"):
            bots.append((klasse, p, seite, 3, 2, 1.5, {"kerze": "1h", "tp_r": 1.0}))
    bots += VOLLGAS + MEME
    return bots



START_BOTS = _start_bots()
FELD_VERSION = 7

def neuer_bot(klasse, p, seite, hebel, risiko, stop_atr, extra=None, gen=1, start=1000.0, ahnen=None, lehren=None):
    return {"klasse": klasse, "p": dict(p), "seite": seite, "hebel": hebel, "risiko": risiko, "stop_atr": stop_atr,
            "tp_r": (extra or {}).get("tp_r"), "nachziehen": bool((extra or {}).get("nachziehen")),
            "sichern": (extra or {}).get("sichern"), "richtig": 0, "falsch": 0,
            "kerze": (extra or {}).get("kerze", "4h"), "gruppe": (extra or {}).get("gruppe"),
            "filter": (extra or {}).get("filter"), "phasen": (extra or {}).get("phasen"),
            "offen": (extra or {}).get("offen", round(MAX_OFFEN * 100)), "rezept": (extra or {}).get("rezept"),
            "geboren": (extra or {}).get("geboren"),
            "gen": gen, "ahnen": ahnen or [], "lehren": lehren or [], "start": float(start), "geld": float(start),
            "pos": {}, "gesperrt": [], "trades": [], "anzahl_trades": 0, "wert": float(start), "hoch": float(start),
            "max_minus": 0.0, "ziel_erreicht": None, "fehler": []}

def kstd(b):
    """Stunden je Kerze dieses Bots (Stunden-, 4-Std.- oder Tageskerzen)."""
    return {"1d": 24, "1h": 1}.get(b.get("kerze"), KERZE_STD)

def zkey(b):
    """Schluessel im Geschichts-Zeugnis (Tagesbots mit Vorsilbe 1d|, Scalper 1h|)."""
    vor = {"1d": "1d|", "1h": "1h|"}.get(b.get("kerze"), "")
    return vor + historie.schluessel(b["klasse"], b["p"], b["seite"], ausstieg(b))

def phase_von(b, kz):
    return historie.phase(kz["c"], len(kz["c"]) - 1, 480 // kstd(b))

def ausstieg(b):
    if b.get("tp_r"):
        return f"TP{b['tp_r']:g}R"
    if b.get("sichern"):
        return "Sichern"
    return "Trail" if b.get("nachziehen") else "ohne"

def ausstieg_extra(name):
    if name.startswith("TP"):
        return {"tp_r": float(name[2:-1])}
    if name == "Sichern":
        return {"sichern": [4, 2]}
    return {"nachziehen": True} if name == "Trail" else {}

def technik(b):
    if b.get("team"):
        return f"TEAM-Bot (lernt aus allen Trades aller Bots) {b['hebel']}x #{b['gen']}"
    if b.get("kerze") == "1d":
        return "TAG-" + _technik(b)
    if b.get("kerze") == "1h":
        return "SCALP-" + _technik(b)
    if b.get("gruppe") == "Vollgas":
        return "VOLLGAS-" + _technik(b)
    if b.get("rezept"):
        f = b.get("filter")
        return "LABOR-" + _technik(b) + (f" +Filter {f['klasse']}" if f else "")
    return _technik(b)

def _technik(b):
    return (f"{'SHORT' if b['seite'] == 'short' else 'LONG'}-{b['klasse']}"
            f"({','.join(f'{k}={v}' for k, v in b['p'].items())}) {ausstieg(b)} {b['hebel']}x #{b['gen']}")

def name_von(b):
    return f"{b['spitzname']} ({technik(b)})" if b.get("spitzname") else technik(b)

def namen_vergeben(a):
    """Jeder Bot bekommt einen Spitznamen; ein Nachfolger heisst neu (sein Vorgaenger steht in 'ahnen')."""
    benutzt = ({b.get("spitzname") for b in a["bots"]} | {t.get("spitzname") for t in a.get("friedhof", [])}
               | {x.get("raus") for x in a.get("abloesungen", [])})
    for b in a["bots"]:
        if b.get("spitzname"):
            continue
        name, runde = None, 1
        while name is None:
            frei = [n if runde == 1 else f"{n} {runde}" for n in NAMEN]
            name = next((n for n in frei if n not in benutzt), None)
            runde += 1
        b["spitzname"] = name
        benutzt.add(name)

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

def kerzen_laden(hole, symbol, jetzt_ms, intervall=None):
    roh = hole(f"{API}/klines", {"symbol": symbol, "interval": intervall or f"{KERZE_STD}h", "limit": KERZEN})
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

def bewertung(r, grund):
    """Jeder Bot bewertet seinen Trade selbst: war er gut oder schlecht?"""
    if r is None:
        return "?"
    if r >= 1:
        return "gut"            # mind. so viel gewonnen wie riskiert
    if r > 0:
        return "ok"
    if r > -0.6:
        return "schwach"        # kleiner Verlust, frueh raus
    return "schlecht"           # Stop oder mehr verloren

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
         "grund": grund, "tage": p["stunden"] // kstd(b), "markt": p.get("markt"), "anstieg_vorher": p["anstieg_vorher"], "hebel": p["hebel"], "phase": p.get("phase"),
         "gewinn": round(rueck - p["einsatz"], 2), "klasse": b["klasse"], "kerze": b.get("kerze", "4h")}
    rb = p.get("risiko_betrag") or 0
    t["r"] = round(max(-5.0, min(20.0, t["gewinn"] / rb)), 2) if rb > 0 else None      # Ergebnis in Vielfachen des Risikos
    t["bewertung"] = bewertung(t["r"], grund)
    b["trades"] = (b["trades"] + [{"asset": asset, **t}])[-200:]
    b["anzahl_trades"] += 1
    b["richtig" if ergebnis > 0 else "falsch"] = b.get("richtig" if ergebnis > 0 else "falsch", 0) + 1
    if grund in ("Stop", "Liquidation") and asset not in b["gesperrt"]:
        b["gesperrt"].append(asset)
    if fb is not None:
        fb.eintragen(name_von(b), asset, t)

def kerze_pruefen(b, asset, p, o, h, l, t, fb):
    """Eine Kerze gegen Stop, Liquidation, Gewinnmitnahme, Sichern, Nachziehen pruefen. True = Position geschlossen."""
    if p["seite"] == "long" and l <= p["stop"]:              # Stop liegt immer vor der Liquidation;
        fill = min(o, p["stop"])                               # nur eine Kurs-Luecke kann darueber springen
        schliessen(b, asset, fill, "Liquidation" if fill <= p["liq"] else "Stop", t, fb)
        return True
    if p["seite"] == "short" and h >= p["stop"]:
        fill = max(o, p["stop"])
        schliessen(b, asset, fill, "Liquidation" if fill >= p["liq"] else "Stop", t, fb)
        return True
    r, c0, lang = p.get("r"), p.get("c0"), p["seite"] == "long"
    if r and c0 and b.get("tp_r"):                             # Gewinnmitnahme bei tp_r x Risiko-Abstand
        weg = min(b["tp_r"] * r, b.get("tp_max") or 9.9)         # ... aber spaetestens bei tp_max Kursbewegung
        ziel = c0 * (1 + weg) if lang else c0 * (1 - weg)
        if (lang and h >= ziel) or (not lang and l <= ziel):
            schliessen(b, asset, max(o, ziel) if lang else min(o, ziel), "Gewinnmitnahme", t, fb)
            return True
    if r and c0 and b.get("sichern"):                          # ab +4R Gewinn: Stop auf +2R -> Gewinn gesichert
        a_, b_ = b["sichern"]
        if lang and h >= c0 * (1 + a_ * r):
            p["stop"] = max(p["stop"], c0 * (1 + b_ * r))
        elif not lang and l <= c0 * (1 - a_ * r):
            p["stop"] = min(p["stop"], c0 * (1 - b_ * r))
    if c0 and b.get("ratsche"):                                # Gewinn-Ratsche: ab +ab % im Plus bleiben
        ab, anteil = b["ratsche"]                              # mind. anteil des besten Standes gesichert
        if lang:
            p["best"] = max(p.get("best", c0), h)
            if p["best"] >= c0 * (1 + ab):
                p["stop"] = max(p["stop"], c0 * (1 + anteil * (p["best"] / c0 - 1)))
        else:
            p["best"] = min(p.get("best", c0), l)
            if p["best"] <= c0 * (1 - ab):
                p["stop"] = min(p["stop"], c0 * (1 - anteil * (1 - p["best"] / c0)))
    if r and c0 and b.get("nachziehen"):                       # ab +1R: Stop zieht im Abstand 1R hinterher
        if lang and h >= c0 * (1 + r):
            p["stop"] = max(p["stop"], h * (1 - r))
        elif not lang and l <= c0 * (1 - r):
            p["stop"] = min(p["stop"], l * (1 + r))
    return False

def stunden_pruefen(b, asset, kz, fb):
    """Neue Kerzen seit dem letzten Lauf: Finanzierung, Stop, Liquidation (mit Hoch/Tief der Kerze)."""
    p = b["pos"][asset]
    for i, t in enumerate(kz["t"]):
        if t <= p["seit"]:
            continue
        p["stunden"] += kstd(b)
        b["geld"] -= p["einsatz"] * p["hebel"] * 0.0000125 * kstd(b)
        if kerze_pruefen(b, asset, p, kz["o"][i], kz["h"][i], kz["l"][i], t, fb):
            return
        p["letzter"] = kz["c"][i]
    p["seit"] = kz["t"][-1]

def zwischen_pruefen(b, asset, kz1, fb):
    """Ueberwachung zwischen den Entscheidungen: jede Stunde (Lauf alle 20 Min.) werden offene Positionen mit den
    Stundenkerzen gegen Stop und Gewinnziel geprueft - so geht niemand erst Stunden spaeter raus."""
    p = b["pos"][asset]
    ab = (dt.datetime.strptime(p["seit"], "%Y-%m-%d %H:00") + dt.timedelta(hours=kstd(b))).strftime("%Y-%m-%d %H:00")
    for i, t in enumerate(kz1["t"]):
        if t < ab or t <= p.get("geprueft", ""):
            continue
        if kerze_pruefen(b, asset, p, kz1["o"][i], kz1["h"][i], kz1["l"][i], t, fb):
            return True
        p["geprueft"], p["letzter"] = t, kz1["c"][i]
    return False

def offenes_risiko(b):
    return sum(p["risiko_betrag"] for p in b["pos"].values())

def einsteigen(b, asset, kz, w):
    c, atr = kz["c"][-1], ind.atr(kz["h"], kz["l"], kz["c"])[-1]
    if not atr:
        return
    liq_abstand = 0.9 / b["hebel"]
    abstand = min(b["stop_atr"] * atr / c, 0.6 * liq_abstand)
    risiko_betrag = w * b["risiko"] / 100
    if offenes_risiko(b) + risiko_betrag > b.get("offen", MAX_OFFEN * 100) / 100 * w + 1e-9:
        return
    hebelbetrag = risiko_betrag / (abstand + 2 * KOSTEN)
    einsatz = min(hebelbetrag / b["hebel"], w * max(MAX_EINSATZ, b["risiko"] / 100), b["geld"] / (1 + KOSTEN * b["hebel"]))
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
                       "anstieg_vorher": (c / ref - 1) if long else (ref / c - 1),
                       "phase": phase_von(b, kz), "markt": dict(MARKT_JETZT)}

def bot_drin(b, asset, kz, signale):
    """Signal eines Bots: Einstiegs-Strategie und (bei Labor-Rezepten) zusaetzlich die Filter-Strategie."""
    def sig(klasse, p):
        k = (klasse, tuple(sorted(p.items())), b["seite"], asset, b.get("kerze", "4h"))
        if k not in signale:
            signale[k] = sk.signal(lambda: KLASSEN[klasse](**p), kz, 365 * 24, short=b["seite"] == "short")[0]
        return signale[k]
    f = b.get("filter")
    return sig(b["klasse"], b["p"]) and (not f or sig(f["klasse"], f["p"]))

NEWS_SPERRE = set()      # je Lauf: Richtungen, die allein wegen Nachrichten pausiert sind
# Florian 27.12.: Arena-Bots handeln auch bei Angst und fallendem Bitcoin (Erfahrung sammeln). Nur die Firma
# behaelt die im Labor getesteten Marktpausen. Nachrichten koennen weiterhin neue Einstiege pausieren.
ARENA_OHNE_ANGST = True

def markt_gesperrt(b, asset, nachrichten_sperre, alt_long_sperre):
    """Marktfilter. Labor-Rezepte mit eigenem Markt-Gen entscheiden selbst (im Labor 2018-26 getestet):
    None = keine Pause, angst / btc / beide = Long-Pause bei extremer Angst / fallendem Bitcoin.
    Nachrichten pausieren immer."""
    if ARENA_OHNE_ANGST and not b.get("firma"):
        return b["seite"] in nachrichten_sperre                  # Arena bekommt hier nur die Nachrichten-Sperre
    r = b.get("rezept")
    if not r or "markt" not in r:
        return b["seite"] in nachrichten_sperre or (alt_long_sperre and b["seite"] == "long" and asset != "BTCUSDT")
    if b["seite"] in NEWS_SPERRE:
        return True
    if b["seite"] != "long" or not r["markt"]:
        return False
    fng = MARKT_JETZT.get("fng")
    if r["markt"] in ("angst", "beide") and fng is not None and fng < ANGST_GRENZE:
        return True
    return r["markt"] in ("btc", "beide") and alt_long_sperre and asset != "BTCUSDT"

def stundenlauf_bot(b, kerzen, signale, fb, gemeinsam_gesperrt=(), zeugnis=None, nachrichten_sperre=(), alt_long_sperre=False):
    b["fehler"] = []
    for asset, kz in kerzen.items():
        try:
            if not kz or len(kz["c"]) < 260:
                continue
            if asset not in b["pos"] and not coin_ok(b, asset):
                continue
            if asset in b["pos"]:
                stunden_pruefen(b, asset, kz, fb)
            drin = bot_drin(b, asset, kz, signale)
            if not drin and asset in b["gesperrt"]:
                b["gesperrt"].remove(asset)
            if asset in b["pos"]:
                b["pos"][asset]["letzter"] = kz["c"][-1]
                if not drin:
                    schliessen(b, asset, kz["c"][-1], "Signal weg", kz["t"][-1], fb)
            elif (drin and asset not in b["gesperrt"] and f"{asset}|{b['seite']}" not in gemeinsam_gesperrt
                  and not markt_gesperrt(b, asset, nachrichten_sperre, alt_long_sperre)
                  and (not b.get("phasen") or phase_von(b, kz) in b["phasen"])
                  and (b.get("rezept") or historie.erlaubt(zeugnis, zkey(b), phase_von(b, kz)))):
                einsteigen(b, asset, kz, wert(b))
        except Exception as x:
            b["fehler"].append(f"{asset}: {x}")
    b["wert"] = wert(b)
    b["hoch"] = max(b["hoch"], b["wert"])
    b["max_minus"] = min(b["max_minus"], b["wert"] / b["hoch"] - 1)

def schatten_von(b):
    """Schatten-Zwilling eines Long-Bots: gleiche Strategie, aber OHNE Marktfilter (Angst, fallender Bitcoin,
    Nachrichten) und ohne echtes Geld. So sammeln gesperrte Long-Bots trotzdem Erfahrung, und der Vergleich
    echt vs. Schatten zeigt live, ob die Marktfilter Geld sparen oder kosten."""
    if "schatten" not in b:
        b["schatten"] = neuer_bot(b["klasse"], b["p"], b["seite"], b["hebel"], b["risiko"], b["stop_atr"],
                                  {"tp_r": b.get("tp_r"), "sichern": b.get("sichern"), "nachziehen": b.get("nachziehen"),
                                   "kerze": b.get("kerze", "4h"), "gruppe": b.get("gruppe")}, start=b["start"])
    return b["schatten"]

def schatten_lauf(b, kerzen, signale, gemeinsam_gesperrt, zeugnis):
    sh = schatten_von(b)
    vorher = sh["anzahl_trades"]
    stundenlauf_bot(sh, kerzen, signale, None, gemeinsam_gesperrt, zeugnis, (), False)
    sh["trades"] = sh["trades"][-50:]
    if sh["wert"] < TOD_ANTEIL * sh["start"]:               # Schatten waere pleite: merken und neu anfangen
        b["schatten_pleiten"] = b.get("schatten_pleiten", 0) + 1
        del b["schatten"]
    return sh["anzahl_trades"] - vorher

def schatten_bilanz(a):
    """Zusammenfassung aller Schatten-Zwillinge fuer Uebersicht und Chat."""
    longs = [b for b in a["bots"] if b.get("schatten")]
    if not longs:
        return None
    sh = [b["schatten"] for b in longs]
    return {"bots": len(longs), "trades": sum(x["anzahl_trades"] for x in sh),
            "richtig": sum(x.get("richtig", 0) for x in sh), "falsch": sum(x.get("falsch", 0) for x in sh),
            "offen": sum(len(x["pos"]) for x in sh),
            "schatten_wert": round(sum(x["wert"] for x in sh), 2), "echt_wert": round(sum(b["wert"] for b in longs), 2),
            "start": round(sum(b["start"] for b in longs), 2)}

# ---------- Strategie-Labor: gemeinsam entwickelte Rezepte ersetzen die schwaechsten Bots ----------
def rezept_zu_bot(r, start=1000.0, gen=1, geboren=None, ahnen=None, lehren=None):
    aus = r.get("ausstieg", "ohne")
    extra = {"kerze": r.get("kerze", "4h"), "filter": r.get("filter"), "phasen": r.get("phasen"),
             "offen": r.get("offen", 30), "rezept": r, "gruppe": "Labor", "geboren": geboren}
    if aus.startswith("TP"):
        extra["tp_r"] = float(aus[2:-1])
    elif aus in ("Sichern", "Sichern2"):
        extra["sichern"] = [4, 2] if aus == "Sichern" else [2, 1]
    elif aus == "Nachziehen":
        extra["nachziehen"] = True
    return neuer_bot(r["klasse"], r["p"], r["seite"], r["hebel"], r["risiko"], r["stop_atr"], extra, gen, start,
                     ahnen, lehren)

def labor_laden():
    try:
        return historie.laden(LABOR_DATEI)
    except Exception:
        return None

def labor_abloesen(a, lab, jetzt, stunde, fb=None):
    """Neues Labor-Ergebnis: die besten neuen Rezepte ersetzen die schwaechsten Bots (die mind. 3 Tage Zeit hatten).
    Der Team-Bot uebernimmt Hebel, Risiko und Risiko-Grenze des Labor-Siegers."""
    if not lab or not lab.get("rezepte") or a.get("labor_version") == lab.get("version"):
        return []
    a["labor_version"] = lab["version"]
    vorhanden = {b["rezept"] and labor_id(b["rezept"]) for b in a["bots"] if b.get("rezept")}
    kand = [e for e in lab["rezepte"] if labor_id(e["rezept"]) not in vorhanden]
    shorts = [e for e in kand if e["rezept"]["seite"] == "short"][:3]          # immer auch Spezialisten fuer
    neu = (shorts + [e for e in kand if e not in shorts])[:LABOR_ABLOESEN]       # fallende Maerkte
    grenze = (jetzt - dt.timedelta(hours=LABOR_SCHONZEIT_STD)).strftime("%Y-%m-%d %H:00")
    alte = sorted([b for b in a["bots"] if not b.get("team") and b.get("gruppe") != "Meme"
                   and (b.get("geboren") or "") <= grenze],
                  key=lambda b: b["wert"] / b["start"])
    erg = []
    for e, alt in zip(neu, alte):
        for asset in list(alt["pos"]):
            schliessen(alt, asset, alt["pos"][asset]["letzter"], "Abgeloest", stunde, fb)
        alt["wert"] = wert(alt)
        a["generation"] += 1
        nb = rezept_zu_bot(e["rezept"], alt["start"], a["generation"], stunde, alt["ahnen"] + [name_von(alt)],
                           [f"Labor: Training {e['train']['jahr']:+.0%}/Jahr, Pruefung 2025-26 {e['test']['jahr']:+.0%}/Jahr"])
        a["bots"][a["bots"].index(alt)] = nb
        a["abloesungen"] = a.get("abloesungen", []) + [{"raus": alt.get("spitzname")}]   # Name bleibt vergeben
        namen_vergeben(a)
        a["abloesungen"].pop()
        eintrag = {"zeit": stunde, "raus": alt.get("spitzname"), "raus_wert": round(alt["wert"], 2),
                   "rein": nb.get("spitzname"), "rezept": e.get("beschreibung", ""),
                   "train": e["train"]["jahr"], "test": e["test"]["jahr"]}
        a["abloesungen"] = (a.get("abloesungen", []) + [eintrag])[-40:]
        chat(a, stunde, "Labor", f"{nb.get('spitzname')} ersetzt {alt.get('spitzname')} ({_pz(alt['wert'] / alt['start'] - 1)}). "
             f"Neues Rezept: {e.get('beschreibung', '')}. Geschichte: Training {_pz(e['train']['jahr'])}/Jahr, "
             f"Pruefung 2025-26 {_pz(e['test']['jahr'])}/Jahr.", "neu")
        erg.append(eintrag)
    champ = lab["rezepte"][0]["rezept"]
    for t in a["bots"]:
        if t.get("team"):
            pass                                  # seit 27.12. bestimmt der Team-Bot sein Risiko selbst (Erfahrungsbuch)
    return erg

def labor_id(r):
    import labor
    return labor.rid(r)

# ---------- Die Firma: Abteilungen mit eigenem Budget, der Chef verteilt das Geld ----------
# Labor-Test (27.12.): ein Portfolio der besten Long-Rezepte mit 0,5 % Risiko je Trade und hoechstens 10 %
# gleichzeitig war am besten (2018-24 +168 %/J, 2025-26 +74 %/J, groesster Rueckgang -39 %). Mehr Risiko wurde
# schlechter, eine Verteilung nach Marktlage (Chef schaltet Teams um) ebenfalls. Darum: kleine Einsaetze, viele Rezepte.
FIRMA_ABTEILUNGEN, FIRMA_RISIKO, FIRMA_OFFEN, FIRMA_UMBAU_TAGE = 8, 0.5, 10, 7

def firma_aufbauen(a, lab, jetzt, stunde, start=1000.0):
    """Erste Gruendung oder woechentlicher Umbau: die besten Long-Rezepte des Labors bekommen je ein gleiches Budget."""
    f = a.get("firma")
    if not lab or not lab.get("rezepte"):
        return f
    if f and f.get("umbau") and jetzt - dt.datetime.strptime(f["umbau"], "%Y-%m-%d %H:00").replace(
            tzinfo=dt.timezone.utc) < dt.timedelta(days=FIRMA_UMBAU_TAGE):
        return f
    rez = [e for e in lab["rezepte"] if e["rezept"]["seite"] == "long"][:FIRMA_ABTEILUNGEN]
    if not rez:
        return f
    if f:                                                        # Umbau: alles zum letzten Kurs schliessen
        for b in f["abteilungen"]:
            for asset in list(b["pos"]):
                schliessen(b, asset, b["pos"][asset]["letzter"], "Firmen-Umbau", stunde, None)
        kasse = sum(wert(b) for b in f["abteilungen"])
    else:
        kasse = start
        f = {"start": start, "gegruendet": stunde, "verlauf": []}
    n = len(rez)
    teile = []
    for i, e in enumerate(rez):
        b = rezept_zu_bot(e["rezept"], kasse / n, 1, stunde)
        b["risiko"] = FIRMA_RISIKO * n                           # = 0,5 % des ganzen Firmenkontos je Trade
        b["offen"] = FIRMA_OFFEN                                 # je Abteilung hoechstens 10 % ihres Budgets
        b["spitzname"] = f"Abteilung {i + 1}"
        b["firma"] = True
        b["beschreibung"] = e.get("beschreibung", "")
        b["labor"] = {"train": e["train"]["jahr"], "test": e["test"]["jahr"],
                      "dd": min(e["train"]["dd"], e["test"]["dd"])}
        teile.append(b)
    f.update({"abteilungen": teile, "umbau": stunde, "labor_version": lab.get("version"), "kasse_beim_umbau": round(kasse, 2)})
    a["firma"] = f
    chat(a, stunde, "Chef der Firma", f"Neue Aufstellung: {n} Abteilungen mit je {kasse / n:,.0f} Budget, "
         f"0,5 % Risiko je Trade, hoechstens 10 % gleichzeitig im Markt.", "neu")
    return f

def firma_lauf(a, kerzen, kerzen_1d, kerzen_1h, signale, gesperrt, zeugnis, sperre_n, alt_long_sperre, neu_4h, neu_1d, stunde):
    f = a.get("firma")
    if not f:
        return
    for b in f["abteilungen"]:
        b["firma"] = True
        for asset in list(b["pos"]):                           # stuendliche Ueberwachung
            if kerzen_1h.get(asset):
                try:
                    zwischen_pruefen(b, asset, kerzen_1h[asset], None)
                except Exception:
                    pass
        iv = b.get("kerze", "4h")
        if (iv == "1d" and neu_1d) or (iv != "1d" and neu_4h):
            stundenlauf_bot(b, kerzen_1d if iv == "1d" else kerzen, signale, None, gesperrt, zeugnis, sperre_n,
                            alt_long_sperre)
            b["trades"] = b["trades"][-100:]
        b["wert"] = wert(b)
    w = round(sum(b["wert"] for b in f["abteilungen"]), 2)
    f["wert"] = w
    if not f["verlauf"] or f["verlauf"][-1][0][:13] != stunde[:13]:
        f["verlauf"] = (f["verlauf"] + [[stunde, w]])[-1500:]

# ---------- Tod und Nachfolger ----------
def todesursache(b):
    verluste = [t for t in b["trades"] if t["ergebnis"] < 0]
    liq = sum(1 for t in verluste if t["grund"] == "Liquidation")
    fehl = sum(1 for t in verluste if t["grund"] == "Stop" and t["tage"] <= 3)
    return verluste, liq, fehl

def nachfolger(a, toter, gen):
    if toter.get("team"):
        t = team_bot(gen, toter["start"], toter["ahnen"] + [name_von(toter)], seit=toter.get("seit"))
        t["hebel"], t["risiko"], t["offen"] = toter["hebel"], toter["risiko"], toter.get("offen", 30)
        return t
    lab = labor_laden()
    if lab and lab.get("rezepte") and toter.get("gruppe") not in ("Vollgas", "Meme"):
        vorhanden = {labor_id(b["rezept"]) for b in a["bots"] if b.get("rezept") and b is not toter}
        frei = [e for e in lab["rezepte"] if labor_id(e["rezept"]) not in vorhanden]
        if frei:
            e = frei[0]
            return rezept_zu_bot(e["rezept"], toter["start"], gen, None, toter["ahnen"] + [name_von(toter)],
                                 (list(toter["lehren"]) + [f"Labor-Erbe: {e.get('beschreibung', '')}"])[-6:])
    meme = toter.get("gruppe") == "Meme"                      # Meme-Bots lernen nur von Meme-Bots
    lebend = [b for b in a["bots"] if b is not toter and not b.get("team")
              and (b.get("gruppe") == "Meme") == meme]
    seite = [b for b in lebend if b["seite"] == toter["seite"]] or [toter]
    bester = max(seite, key=lambda b: b["wert"])
    verluste, liq, fehl = todesursache(toter)
    hebel, stop_atr, lehren = bester["hebel"], bester["stop_atr"], list(toter["lehren"])
    vollgas = toter.get("gruppe") == "Vollgas"               # Vollgas-Erbe bleibt Vollgas (20 % Risiko)
    if vollgas:
        hebel = toter["hebel"]
    if verluste and liq * 3 >= len(verluste):
        i = HEBEL_STUFEN.index(toter["hebel"]) if toter["hebel"] in HEBEL_STUFEN else 1
        hebel = HEBEL_STUFEN[max(0, i - 1)]
        lehren.append(f"{liq} von {len(verluste)} Verlusten waren Liquidationen -> Hebel auf {hebel}x")
    if verluste and fehl * 2 >= len(verluste):
        stop_atr = min(4.0, toter["stop_atr"] + 0.5)
        lehren.append(f"{fehl} von {len(verluste)} Verlusten waren Fehlausbrueche -> Stop {stop_atr} ATR")
    # Evolution: Der Nachfolger uebernimmt die Strategie des Besten, veraendert ihre Werte leicht (Mutation) und
    # kombiniert sie mit dem Ausstieg des Zweitbesten (Kreuzung). So entstehen neue Strategien, die es noch nicht gab.
    rng = random.Random(gen * 7919 + len(toter.get("ahnen", [])))
    sortiert = sorted(seite, key=lambda b: -b["wert"])
    zweiter = sortiert[1] if len(sortiert) > 1 else bester
    belegt = {(b["klasse"], tuple(sorted(b["p"].items())), b["seite"], ausstieg(b), b.get("kerze", "4h")) for b in lebend}
    wahl_p, wahl_a = dict(bester["p"]), ausstieg(zweiter if rng.random() < 0.5 else bester)
    for _ in range(8):
        kandidat = mutieren(bester["klasse"], bester["p"], rng)
        if (bester["klasse"], tuple(sorted(kandidat.items())), toter["seite"], wahl_a, bester.get("kerze", "4h")) not in belegt:
            wahl_p = kandidat
            break
    aenderung = ", ".join(f"{k} {bester['p'][k]}->{v}" for k, v in wahl_p.items() if bester["p"].get(k) != v) or "gleich"
    lehren.append(f"Evolution: {bester['klasse']} von {bester.get('spitzname', '?')} ({aenderung}), "
                  f"Ausstieg {wahl_a}" + (f" von {zweiter.get('spitzname', '?')}" if zweiter is not bester else ""))
    extra = {**ausstieg_extra(wahl_a), "kerze": "4h" if vollgas else bester.get("kerze", "4h")}
    if vollgas:
        extra["gruppe"], extra["offen"] = "Vollgas", 100
    if meme:
        extra.update({"gruppe": "Meme", "filter": bester.get("filter"), "offen": bester.get("offen", 30)})
    return neuer_bot(bester["klasse"], wahl_p, toter["seite"], hebel, toter["risiko"] if vollgas else bester["risiko"],
                     stop_atr, extra,
                     gen, toter["start"], toter["ahnen"] + [name_von(toter)], lehren[-6:])

GRENZEN = {"stop": (0.03, 0.30), "l": (20, 400), "n": (5, 200), "m": (0.5, 100), "rsi": (5, 45), "k": (0.8, 4.0),
           "f": (1.2, 6.0), "eff": (0.05, 0.8), "w": (3, 50)}

def mutieren(klasse, p, rng):
    """Jeden Wert um bis zu +-30 % veraendern, in sinnvollen Grenzen; ganze Zahlen bleiben ganz."""
    neu = {}
    for k, v in p.items():
        lo, hi = GRENZEN.get(k, (v * 0.5, v * 2))
        x = v * rng.uniform(0.7, 1.3)
        if klasse == "VolaAusbruch" and k == "m":
            lo, hi = 0.5, 3.0
        x = min(hi, max(lo, x))
        neu[k] = int(round(x)) if isinstance(v, int) else round(x, 3)
    return neu

def todesprotokoll(b, zeit, fb):
    verluste, liq, fehl = todesursache(b)
    kat = fb.lehren([name_von(b)], n=3) if fb is not None else []
    return {"name": name_von(b), "zeit": zeit, "endwert": round(b["wert"], 2), "hoch": round(b["hoch"], 2),
            "trades": b["anzahl_trades"], "liquidationen": liq, "fehlausbrueche": fehl,
            "verlusttrades": len(verluste), "fehler": kat}

def feld_mit_geschichte(zeugnis, start=1000.0):
    """Start-Feld; Regeln, die in der Geschichte in ALLEN Marktphasen verloren haben, werden durch die besten noch
    nicht vertretenen Kombinationen derselben Richtung und Kerzenlaenge ersetzt (sonst saessen diese Bots nur herum)."""
    bots = [neuer_bot(*x, gen=1, start=start) for x in START_BOTS]
    if not zeugnis:
        return bots
    tot_ueberall = lambda s: not any(historie.erlaubt(zeugnis, s, ph) for ph in ("auf", "ab", "seit"))
    belegt = {zkey(b) for b in bots}
    for i, b in enumerate(bots):
        if not tot_ueberall(zkey(b)):
            continue
        vor = "1d|" if b.get("kerze") == "1d" else ""
        kand = []
        for k in sb.ALLE:
            for p in k.GITTER:
                for name, extra in AUSSTIEGE:
                    s = vor + historie.schluessel(k.__name__, p, b["seite"], name)
                    e = zeugnis.get("kombis", {}).get(s)
                    if e and s not in belegt and not tot_ueberall(s):
                        kand.append((sum(x["summe_r"] for x in e.values()), k.__name__, p, extra, s))
        if kand:
            _, klasse, p, extra, s = max(kand, key=lambda x: x[0])
            neu = neuer_bot(klasse, p, b["seite"], b["hebel"], b["risiko"], b["stop_atr"], {**extra, "kerze": b.get("kerze", "4h")},
                            gen=1, start=start, lehren=[f"Geschichte: ersetzt {zkey(b)} (in allen Phasen im Minus)"])
            belegt.add(s)
            bots[i] = neu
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

# ---------- Marktwissen (kostenlos): Fear & Greed, Funding, Bitcoin als Leitwert ----------
MARKT_JETZT = {}          # wird je Lauf gesetzt und bei jedem Einstieg mitgeschrieben (spaetere Auswertung)
ANGST_GRENZE = 25

def markt_sperren(markt, kerzen):
    """Geschichte 2018/21-26 (4-Std.): neue Longs bei Extremer Angst (Fear & Greed < 25, Vortag) verloren -> Profit
    Factor 1,116 -> 1,145 ohne sie; Altcoin-Longs bei fallendem Bitcoin: 1,116 -> 1,132. Beide Filter pausieren nur
    Einstiege. Rueckgabe (gesperrte Richtungen, Altcoin-Long-Sperre, Begruendungen)."""
    sperre, gruende = set(), []
    fng = (markt or {}).get("fng")
    if fng is not None and fng < ANGST_GRENZE:
        sperre.add("long")
        gruende.append(f"Fear & Greed {fng} (extreme Angst): keine neuen Longs")
    btc = kerzen.get("BTCUSDT")
    btc_ab = bool(btc) and historie.phase(btc["c"], len(btc["c"]) - 1) == "ab"
    if btc_ab:
        gruende.append("Bitcoin faellt (20 Tage): keine neuen Altcoin-Longs")
    return sperre, btc_ab, gruende

# ---------- Team-Bot: arbeitet mit den Tipps aller Bots und lernt, wessen Tipps etwas taugen ----------
TEAM_MAX_JE_RICHTUNG = 4          # Klumpenrisiko: hoechstens 4 Positionen je Richtung (Coins laufen oft gleich)
TEAM_KANDIDATEN, TEAM_SCHWELLE, TEAM_UEBERGEWICHT = 15, 3.0, 1.5

def team_bot(gen=1, start=1000.0, ahnen=None, seit=None):
    b = neuer_bot("Team", {}, "long", 3, 5, 2.5, {"sichern": [4, 2]}, gen=gen, start=start, ahnen=ahnen)
    b.update({"team": True, "spitzname": "Team" if gen == 1 else f"Team {gen}", "seit": seit})
    return b

def tipp_gewicht(a, name):
    """Wie gut waren die Tipps dieses Bots fuer das Team? Start 1,0; jeder gute Tipp hebt, jeder schlechte senkt
    (geglaettet: 2 x (gut+1)/(gut+schlecht+2), also zwischen 0 und 2)."""
    g, s_ = (a.get("tipp_bilanz") or {}).get(name, [0, 0])
    return 2 * (g + 1) / (g + s_ + 2)

def team_stimmen(a, kerzen, signale, zeugnis, nachrichten_sperre, gesperrt, alt_long_sperre=False, kerzen_1d=None):
    """Die 15 Bots mit der besten Mischung aus eigenem Ergebnis und Tipp-Bilanz geben je Coin ihre Richtung als Tipp
    (nur erlaubte Signale). Stimmen zaehlen nach Tipp-Gewicht. Einstieg ab Summe 3,0 und 1,5x mehr als die Gegenseite.
    Rueckgabe {coin: (richtung, summe, [namen])}."""
    alle = [b for b in a["bots"] if not b.get("team") and b.get("kerze") != "1h"]
    # Nur wer gerade im Markt ist oder schon gehandelt hat, kann einen Tipp aus Erfahrung geben; Rest fuellt auf.
    wertung = lambda b: -(b["wert"] / b["start"]) * tipp_gewicht(a, b.get("spitzname"))
    # Die im Labor gemeinsam entwickelten Rezepte zaehlen zuerst (sie haben 2018-24 UND 2025-26 verdient).
    labor = sorted((b for b in alle if b.get("rezept")), key=wertung)
    aktiv = sorted((b for b in alle if not b.get("rezept") and (b["pos"] or b["anzahl_trades"])), key=wertung)
    rest = sorted((b for b in alle if not b.get("rezept") and not (b["pos"] or b["anzahl_trades"])), key=wertung)
    kandidaten = (labor + aktiv + rest)[:TEAM_KANDIDATEN]
    ergebnis = {}
    for asset, kz in kerzen.items():
        if not kz or len(kz["c"]) < 260:
            continue
        st_ = {"long": [], "short": []}
        for b in kandidaten:
            kz_b = (kerzen_1d or {}).get(asset) if b.get("kerze") == "1d" else kz
            if not kz_b or not coin_ok(b, asset):
                continue
            try:
                sig = bot_drin(b, asset, kz_b, signale) and (not b.get("phasen") or phase_von(b, kz_b) in b["phasen"])
            except Exception:
                sig = False
            if sig and (b.get("rezept") or historie.erlaubt(zeugnis, zkey(b), phase_von(b, kz_b))):
                st_[b["seite"]].append(b.get("spitzname", "?"))
        summe = {k: sum(tipp_gewicht(a, n) for n in v) for k, v in st_.items()}
        for seite, gegen in (("long", "short"), ("short", "long")):
            if summe[seite] >= TEAM_SCHWELLE and summe[seite] >= TEAM_UEBERGEWICHT * summe[gegen] \
                    and seite not in nachrichten_sperre and f"{asset}|{seite}" not in gesperrt \
                    and not (alt_long_sperre and seite == "long" and asset != "BTCUSDT"):
                ergebnis[asset] = (seite, round(summe[seite], 1), st_[seite])
    return ergebnis

def team_lauf(t, kerzen, stimmen, fb, a=None):
    t["fehler"] = []
    bilanz = (a.setdefault("tipp_bilanz", {}) if a is not None else {})
    def abrechnen(asset, tippgeber):
        if asset in t["pos"] or not t["trades"]:
            return
        gut = t["trades"][-1]["ergebnis"] > 0
        for n in list(bilanz):                       # neuere Erfahrungen zaehlen mehr: alte Tipps verblassen (x0,97)
            bilanz[n] = [round(bilanz[n][0] * 0.97, 3), round(bilanz[n][1] * 0.97, 3)]
        for n in tippgeber:
            g, s_ = bilanz.get(n, [0, 0])
            bilanz[n] = [g + gut, s_ + (not gut)]
    for asset in list(t["pos"]):
        kz = kerzen.get(asset)
        if not kz:
            continue
        tippgeber = t["pos"][asset].get("tippgeber", [])
        try:
            stunden_pruefen(t, asset, kz, fb)
            if asset in t["pos"]:
                t["pos"][asset]["letzter"] = kz["c"][-1]
                st_ = stimmen.get(asset)
                if not st_ or st_[0] != t["pos"][asset]["seite"]:       # Team ist sich nicht mehr einig -> raus
                    schliessen(t, asset, kz["c"][-1], "Team uneinig", kz["t"][-1], fb)
            abrechnen(asset, tippgeber)
        except Exception as x:
            t["fehler"].append(f"{asset}: {x}")
    for asset, (seite, n, namen) in sorted(stimmen.items(), key=lambda kv: -kv[1][1]):
        if asset in t["pos"] or asset in t["gesperrt"]:
            continue
        if sum(1 for p in t["pos"].values() if p["seite"] == seite) >= TEAM_MAX_JE_RICHTUNG:
            continue
        t["seite"] = seite
        einsteigen(t, asset, kerzen[asset], wert(t))
        if asset in t["pos"]:
            t["pos"][asset]["tippgeber"] = list(namen)
    for asset in list(t["gesperrt"]):
        if asset not in stimmen:
            t["gesperrt"].remove(asset)
    t["wert"] = wert(t)
    t["hoch"] = max(t["hoch"], t["wert"])
    t["max_minus"] = min(t["max_minus"], t["wert"] / t["hoch"] - 1)

# ---------- Lern-Team (Florian 27.12.): der Team-Bot lernt aus JEDEM Trade aller Bots ----------
# Jeder abgeschlossene Trade landet im Erfahrungsbuch, sortiert nach Strategie, Richtung, Kerze, Marktphase und
# Stimmung (Angst ja/nein). Neuere Trades zaehlen mehr. Der Team-Bot nimmt nur Signale, deren Lage im
# Erfahrungsbuch nachweislich Geld bringt, und setzt umso mehr, je besser die Erfahrung ist (bis 25 % Risiko).
TEAM_MIN_TRADES, TEAM_MIN_E, TEAM_MAX_POS, TEAM_RISIKO_MAX, TEAM_ERF_VERFALL = 8, 0.15, 8, 25, 0.99

def erf_schluessel(klasse, seite, kerze, phase, fng):
    angst = "angst" if fng is not None and fng < ANGST_GRENZE else "normal"
    return f"{klasse}|{seite}|{kerze}|{phase or '?'}|{angst}", f"{klasse}|{seite}|{kerze}"

def erfahrung_lernen(a, trades):
    buch = a.setdefault("erfahrung", {})
    for b, t in trades:
        if b.get("team") or b.get("firma") or t.get("r") is None:
            continue
        seite = "short" if t["short"] else "long"
        for k in erf_schluessel(t.get("klasse", b["klasse"]), seite, t.get("kerze", b.get("kerze", "4h")),
                                t.get("phase"), (t.get("markt") or {}).get("fng")):
            e = buch.setdefault(k, {"n": 0.0, "r": 0.0, "gut": 0, "schlecht": 0})
            e["n"] = round(e["n"] * TEAM_ERF_VERFALL + 1, 3)
            e["r"] = round(e["r"] * TEAM_ERF_VERFALL + max(-3.0, min(10.0, t["r"])), 3)
            e["gut" if t["r"] > 0 else "schlecht"] += 1
        a["erfahrung_trades"] = a.get("erfahrung_trades", 0) + 1

def erwartung(a, fein, grob):
    """Erwarteter Gewinn je Trade in Vielfachen des Risikos (vorsichtig gegen 0 gezogen) und die Datenmenge."""
    buch = a.get("erfahrung", {})
    for k in (fein, grob):
        e = buch.get(k)
        if e and e["n"] >= TEAM_MIN_TRADES:
            return e["r"] / (e["n"] + 5), e["n"], k
    return None, 0, None

def team_lern_lauf(t, a, kerzen, kerzen_1d, signale, nachrichten_sperre, gesperrt, fb, zeit_):
    fng = MARKT_JETZT.get("fng")
    t["fehler"] = []
    # 1) offene Positionen: raus, wenn die Erfahrung fuer diese Lage inzwischen negativ ist
    for asset in list(t["pos"]):
        kz = kerzen.get(asset)
        if not kz:
            continue
        try:
            stunden_pruefen(t, asset, kz, fb)
            p = t["pos"].get(asset)
            if p and p.get("quelle"):
                e = a.get("erfahrung", {}).get(p["quelle"])
                if e and e["n"] >= TEAM_MIN_TRADES and e["r"] / (e["n"] + 5) < 0:
                    schliessen(t, asset, kz["c"][-1], "Erfahrung kippt", kz["t"][-1], fb)
        except Exception as x:
            t["fehler"].append(f"{asset}: {x}")
    # 2) alle Signale aller Bots sammeln und nach Erfahrung bewerten
    beste = {}
    for b in a["bots"]:
        if b.get("team") or b.get("kerze") == "1h":
            continue
        quelle = kerzen_1d if b.get("kerze") == "1d" else kerzen
        for asset, kz in (quelle or {}).items():
            if not kz or len(kz["c"]) < 260 or not coin_ok(b, asset):
                continue
            try:
                if not bot_drin(b, asset, kz, signale):
                    continue
                ph = phase_von(b, kz)
            except Exception:
                continue
            if b.get("phasen") and ph not in b["phasen"]:
                continue
            fein, grob = erf_schluessel(b["klasse"], b["seite"], b.get("kerze", "4h"), ph, fng)
            e_, n_, k_ = erwartung(a, fein, grob)
            if e_ is None:
                continue
            alt = beste.get((asset, b["seite"]))
            if not alt or e_ > alt[0]:
                beste[(asset, b["seite"])] = (e_, n_, k_, b.get("spitzname", "?"), b)
    # 3) die besten Gelegenheiten nehmen
    plan = sorted(((k, v) for k, v in beste.items() if v[0] >= TEAM_MIN_E), key=lambda kv: -kv[1][0])
    neu = []
    for (asset, seite), (e_, n_, k_, name, b) in plan:
        if len(t["pos"]) >= TEAM_MAX_POS:
            break
        if asset in t["pos"] or asset in t["gesperrt"] or seite in nachrichten_sperre or f"{asset}|{seite}" in gesperrt:
            continue
        if beste.get((asset, "short" if seite == "long" else "long"), (-9,))[0] >= e_:
            continue                                          # Gegenseite hat bessere Erfahrung
        if sum(1 for p in t["pos"].values() if p["seite"] == seite) >= TEAM_MAX_JE_RICHTUNG + 1:
            continue
        kz = (kerzen_1d if b.get("kerze") == "1d" else kerzen).get(asset)
        t["seite"], t["stop_atr"] = seite, b["stop_atr"]
        t["risiko"] = round(min(TEAM_RISIKO_MAX, max(2.0, 40 * e_)), 1)
        t["offen"] = 100
        einsteigen(t, asset, kz, wert(t))
        if asset in t["pos"]:
            t["pos"][asset].update({"quelle": k_, "tippgeber": [name], "erwartung": round(e_, 2)})
            neu.append(f"{asset.replace('USDT', '')} {seite.upper()} ({k_.split('|')[0]}, Erfahrung {e_:+.2f}R aus "
                       f"{n_:.0f} Trades, Risiko {t['risiko']} %)")
    for asset in list(t["gesperrt"]):
        if not any(k[0] == asset for k in beste):
            t["gesperrt"].remove(asset)
    t["wert"] = wert(t)
    t["hoch"] = max(t["hoch"], t["wert"])
    t["max_minus"] = min(t["max_minus"], t["wert"] / t["hoch"] - 1)
    if neu:
        chat(a, zeit_, t.get("spitzname", "Team"), "Ich steige ein, weil unsere Erfahrung dafuer spricht: " + "; ".join(neu[:4]), "team")

def erfahrung_top(a, n=5, schlechteste=False):
    buch = [(k, e["r"] / (e["n"] + 5), e) for k, e in (a.get("erfahrung") or {}).items()
            if e["n"] >= TEAM_MIN_TRADES and k.count("|") == 4]
    return sorted(buch, key=lambda x: x[1], reverse=not schlechteste)[:n]

# ---------- Echtgeld-Reife des Team-Bots (nur Anzeige - Echtgeld bleibt gesperrt, Freigabe nur durch Florian) ----------
REIFE = [("tage", 90, "mind. 90 Tage Laufzeit"), ("trades", 100, "mind. 100 abgeschlossene Trades"),
         ("pf", 1.3, "Profit Factor mind. 1,3 (nach Kosten)"), ("rueckgang", -0.35, "groesster Rueckgang hoechstens -35 %"),
         ("phasen", 2, "Gewinn in mind. 2 Marktphasen"), ("rang", 0.25, "im besten Viertel aller Bots"),
         ("benchmark", 0.0, "besser als Bitcoin einfach halten (seit Start)")]

def echtgeld_reife(a, jetzt):
    team = next((b for b in a["bots"] if b.get("team")), None)
    if not team:
        return []
    tr = team["trades"]
    gew, verl = sum(t["gewinn"] for t in tr if t.get("gewinn", 0) > 0), -sum(t["gewinn"] for t in tr if t.get("gewinn", 0) < 0)
    pf = gew / verl if verl else (9.9 if gew else 0.0)
    phasen = {}
    for t in tr:
        if t.get("phase"):
            phasen[t["phase"]] = phasen.get(t["phase"], 0) + t.get("gewinn", 0)
    seit = dt.datetime.strptime(team.get("seit") or jetzt.strftime("%Y-%m-%d %H:00"), "%Y-%m-%d %H:00").replace(tzinfo=dt.timezone.utc)
    rang = sorted(a["bots"], key=lambda b: -b["wert"] / b["start"]).index(team) / max(1, len(a["bots"]) - 1)
    werte = {"tage": (jetzt - seit).days, "trades": team["anzahl_trades"], "pf": round(pf, 2),
             "rueckgang": round(team["max_minus"], 3), "phasen": sum(1 for v in phasen.values() if v > 0), "rang": round(rang, 2),
             "benchmark": round((team["wert"] / team["start"] - 1) - ((a.get("btc_jetzt") or 1) / (a.get("btc_start") or 1) - 1), 4)}
    erfuellt = lambda k, ziel: (werte[k] > ziel if k == "benchmark" else werte[k] >= ziel) if k != "rang" else werte[k] <= ziel
    return [{"name": n, "wert": werte[k], "ziel": z, "ok": erfuellt(k, z)} for k, z, n in REIFE]

# ---------- Bot-Chat: was die Bots einander sagen (nur aus echten Ereignissen) ----------
def chat(a, zeit, von, text_, art="info"):
    a["chat"] = (a.get("chat", []) + [{"zeit": zeit, "von": von, "text": text_, "art": art}])[-200:]

def _pz(x):
    return f"{x:+.1%}".replace(".", ",")

def tipp_zu(t):
    import fehlerbuch
    if t["ergebnis"] > 0:
        return {"Signal weg": "Gewinner laufen lassen, bis das Signal dreht - hat sich gelohnt.",
                "Gewinnmitnahme": "Gewinn bei 2R mitgenommen und wieder eingesetzt.",
                "Stop": "Gesicherter Gewinn: Stop war schon im Plus nachgezogen.",
                "Team uneinig": "Raus, als die Besten sich nicht mehr einig waren."}.get(t["grund"], "Gewinn realisiert.")
    return fehlerbuch.KATEGORIEN.get(fehlerbuch.einordnen(t), "Verlust notiert.")

def nachrichten_sperre_von(lage):
    """Nachrichten koennen nur Einstiege pausieren, nie kaufen/verkaufen: kauf_erlaubt=False -> keine neuen Longs;
    bestaetigte starke positive Meldung (24 h) -> keine neuen Shorts."""
    if not lage:
        return set()
    sperre = set()
    if lage.get("kauf_erlaubt") is False:
        sperre.add("long")
    if any(e.get("richtung") == 1 and e.get("status") == "bestaetigt" and e.get("staerke") == "hoch"
           for e in lage.get("ereignisse", [])):
        sperre.add("short")
    return sperre

ZEUGNIS_DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "historie_zeugnis.json")

def faellig(letzte, std, jetzt):
    """Gibt es seit der Kerze 'letzte' (Startzeit) schon eine neue abgeschlossene Kerze dieser Laenge?"""
    if not letzte:
        return True
    start = dt.datetime.strptime(letzte, "%Y-%m-%d %H:00").replace(tzinfo=dt.timezone.utc)
    return jetzt >= start + dt.timedelta(hours=2 * std)

def stundenlauf(st, hole, fb, start_kapital=1000.0, kerzen=None, jetzt=None, friedhof_datei=None, zeugnis=False,
                nachrichten=None, markt=None, kerzen_1d=None, kerzen_1h=None):
    jetzt = jetzt or dt.datetime.now(dt.timezone.utc)
    stunde = jetzt.strftime("%Y-%m-%d %H:00")
    a = st.setdefault("dauer_arena", {"bots": [], "friedhof": [], "generation": 1, "coins": [], "coins_tag": None,
                                      "stunde": None, "laeufe": 0, "ziel": []})
    if a.get("feld") != FELD_VERSION:                          # neues Studien-Feld: alle Bots starten frisch
        a.update({"bots": [], "friedhof": [], "generation": 1, "laeufe": 0, "ziel": [], "stunde": None, "letzte_kerze": None,
                  "gemeinschaft": {"letzte": {}, "gesperrt_bis": {}, "sperren_gesamt": 0}, "feld": FELD_VERSION})
    if not a["bots"]:
        a["bots"] = feld_mit_geschichte(historie.laden(ZEUGNIS_DATEI) if zeugnis is False else zeugnis, start_kapital)
        a["bots"].append(team_bot(1, start_kapital, seit=stunde))
    if not any(b.get("gruppe") == "Vollgas" for b in a["bots"]):   # neue Gruppe dazu, ohne das Feld neu zu starten
        a["bots"][-1:-1] = [neuer_bot(*x, gen=1, start=start_kapital) for x in VOLLGAS]
    if not any(b.get("gruppe") == "Meme" for b in a["bots"]):      # 20.12.: 15 Meme-Coin-Bots dazu
        a["bots"][-1:-1] = [neuer_bot(*x[:6], {**x[6], "geboren": jetzt.strftime("%Y-%m-%d %H:00")}, 1, start_kapital)
                            for x in MEME]
    for b in a["bots"]:                                           # Florian 22.12.: alle 100 %, Gewinn frueh mitnehmen
        florian_regeln(b)
    namen_vergeben(a)
    minute = jetzt.strftime("%Y-%m-%d %H:%M")
    if a.get("lauf_minute") == minute:
        return a
    a["lauf_minute"] = minute
    neu_4h = neu_1d = neu_1h = True
    echter_lauf = kerzen is None
    if kerzen is None:                                          # echter Lauf (alle 20 Minuten)
        if a["coins_tag"] != jetzt.date().isoformat() or len(a["coins"]) != ANZAHL_COINS:
            try:
                a["coins"], a["coins_tag"] = coins_waehlen(hole), jetzt.date().isoformat()
            except Exception:
                a["coins"] = a["coins"] or ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT", "DOGEUSDT"]
        ms = int(jetzt.timestamp() * 1000)
        global AKTUELLE_COINS
        AKTUELLE_COINS = set(a["coins"])
        alle_pos = {x for b in a["bots"] for x in b["pos"]} | set(MEME_COINS)
        def laden(intervall, coins):
            erg = {}
            for c in coins:
                try:
                    erg[c] = kerzen_laden(hole, c, ms, intervall)
                except Exception:
                    erg[c] = None
            return erg
        neueste = lambda kz_: max((k["t"][-1] for k in kz_.values() if k and k["t"]), default=None)
        kerzen_1h = laden("1h", set(a["coins"]) | alle_pos)      # Ueberwachung + Scalper: jede Stunde
        n1 = neueste(kerzen_1h)
        neu_1h = bool(n1) and n1 != a.get("letzte_kerze_1h")
        a["letzte_kerze_1h"] = n1 or a.get("letzte_kerze_1h")
        neu_4h = faellig(a.get("letzte_kerze"), KERZE_STD, jetzt)
        kerzen = laden(f"{KERZE_STD}h", set(a["coins"]) | alle_pos) if neu_4h else {}
        n4 = neueste(kerzen) if kerzen else None
        neu_4h = bool(n4) and n4 != a.get("letzte_kerze")
        if neu_4h:
            a["letzte_kerze"] = n4
        neu_1d = neu_4h and faellig(a.get("letzte_kerze_1d"), 24, jetzt)
        kerzen_1d = laden("1d", set(a["coins"]) | alle_pos) if neu_1d else {}
        n1d = neueste(kerzen_1d) if kerzen_1d else None
        neu_1d = bool(n1d) and n1d != a.get("letzte_kerze_1d")
        if neu_1d:
            a["letzte_kerze_1d"] = n1d
    else:                                                       # Tests: vorgegebene Kerzen
        if kerzen_1d is None:
            kerzen_1d = kerzen
        if kerzen_1h is None:
            kerzen_1h, neu_1h = {}, False
    kerzen_1h = kerzen_1h or {}
    if echter_lauf:
        labor_abloesen(a, labor_laden(), jetzt, stunde, fb)
    if zeugnis is False:
        zeugnis = historie.laden(ZEUGNIS_DATEI)
    g = a.setdefault("gemeinschaft", {"letzte": {}, "gesperrt_bis": {}, "sperren_gesamt": 0})
    g["gesperrt_bis"] = {k: v for k, v in g["gesperrt_bis"].items() if v > stunde}
    signale = {}
    sperre_news = nachrichten_sperre_von(nachrichten)
    if kerzen.get("BTCUSDT"):
        sperre_m, alt_long_sperre, markt_gruende = markt_sperren(markt, kerzen)
        a["btc_faellt"] = alt_long_sperre
    else:                                                       # kein neuer 4-Std.-Lauf: letzte BTC-Lage verwenden
        sperre_m, _, markt_gruende = markt_sperren(markt, {})
        alt_long_sperre = bool(a.get("btc_faellt"))
        if alt_long_sperre:
            markt_gruende = markt_gruende + ["Bitcoin faellt (20 Tage): keine neuen Altcoin-Longs"]
    sperre_n = set(sperre_news) | sperre_m
    NEWS_SPERRE.clear()
    NEWS_SPERRE.update(sperre_news)
    MARKT_JETZT.clear()
    MARKT_JETZT.update({"fng": (markt or {}).get("fng"), "btc_faellt": alt_long_sperre,
                        "funding_btc": (markt or {}).get("funding", {}).get("BTC")})
    btc = kerzen.get("BTCUSDT")
    if btc:
        a["btc_jetzt"] = btc["c"][-1]
        a.setdefault("btc_start", btc["c"][-1])
    a["marktwissen"] = {"fng": (markt or {}).get("fng"), "fng_text": (markt or {}).get("fng_text"),
                        "funding": (markt or {}).get("funding", {}),
                        "gruende": [g_ + (" (gilt nur noch fuer die Firma)" if ARENA_OHNE_ANGST else "") for g_ in markt_gruende]}
    if nachrichten:
        a["markt"] = {"zeit": nachrichten.get("zeit"), "kauf_erlaubt": nachrichten.get("kauf_erlaubt"),
                      "sperre": sorted(sperre_news), "gruende": nachrichten.get("gruende", [])[:3],
                      "meldungen": sorted(nachrichten.get("ereignisse", []), key=lambda e: e.get("veroeffentlicht", ""),
                                          reverse=True)[:6]}
    zeit_ = stunde
    if nachrichten and neu_4h:
        top = sorted(nachrichten.get("ereignisse", []), key=lambda e: e.get("veroeffentlicht", ""), reverse=True)[:1]
        if top:
            chat(a, zeit_, "Nachrichten-Check", f"Neueste Meldung: \"{top[0].get('titel', '')[:120]}\" "
                 f"({'positiv' if top[0].get('richtung', 0) > 0 else 'negativ' if top[0].get('richtung', 0) < 0 else 'neutral'}, "
                 f"{top[0].get('status', '?')}). " + (f"Wegen Nachrichten: neue {' und '.join(sorted(s.upper() for s in sperre_news))}-Einstiege pausiert."
                                                     if sperre_news else "Die Nachrichten geben keinen Grund zur Sperre."), "news")
    if markt_gruende and neu_4h and a["laeufe"] % 3 == 0:
        chat(a, zeit_, "Markt-Check", "; ".join(markt_gruende) + (". Die Arena-Bots handeln trotzdem (Erfahrung sammeln), "
             "nur die Firma pausiert ihre Longs." if ARENA_OHNE_ANGST else ". Shorts und bestehende Positionen laufen weiter."), "news")
    neue_trades = []
    def neue_von(b, vorher):
        return b["trades"][len(b["trades"]) - min(b["anzahl_trades"] - vorher, len(b["trades"])):]
    # 1) Ueberwachung: alle offenen Positionen jede Stunde gegen Stop / Gewinnziel pruefen
    for b in a["bots"]:
        vorher = b["anzahl_trades"]
        for asset in list(b["pos"]):
            if kerzen_1h.get(asset):
                try:
                    zwischen_pruefen(b, asset, kerzen_1h[asset], fb)
                except Exception as x:
                    b.setdefault("fehler", []).append(f"{asset}: {x}")
        if b["anzahl_trades"] > vorher:
            neue_trades += [(b, t) for t in neue_von(b, vorher)]
            b["wert"] = wert(b)
        sh = b.get("schatten")
        if sh:
            for asset in list(sh["pos"]):
                if kerzen_1h.get(asset):
                    try:
                        zwischen_pruefen(sh, asset, kerzen_1h[asset], None)
                    except Exception:
                        pass
            sh["wert"] = wert(sh)
    # 2) Entscheidungen: jeder Bot, sobald fuer seine Kerzenlaenge eine neue Kerze fertig ist
    normale = [b for b in a["bots"] if not b.get("team")]
    for b in normale:
        iv = b.get("kerze", "4h")
        if not {"4h": neu_4h, "1d": neu_1d, "1h": neu_1h}.get(iv, neu_4h):
            continue
        vorher = b["anzahl_trades"]
        kz_ = {"1d": kerzen_1d, "1h": kerzen_1h}.get(iv, kerzen)
        stundenlauf_bot(b, kz_, signale, fb, set(g["gesperrt_bis"]), zeugnis,
                        set(sperre_news) if ARENA_OHNE_ANGST else sperre_n, False if ARENA_OHNE_ANGST else alt_long_sperre)
        neue_trades += [(b, t) for t in neue_von(b, vorher)]
        if b["seite"] == "long" and not ARENA_OHNE_ANGST:
            schatten_lauf(b, kz_, signale, set(g["gesperrt_bis"]), zeugnis)
    def gemeinsam_buchen(trades):
        for b, t in trades:
            schl = f"{t['asset']}|{'short' if t['short'] else 'long'}"
            g["letzte"][schl] = (g["letzte"].get(schl, []) + [round(t["ergebnis"], 4)])[-GEMEINSAM_N:]
            r = g["letzte"][schl]
            if len(r) >= GEMEINSAM_N and sum(1 for x in r if x < 0) >= GEMEINSAM_VERLUSTE and schl not in g["gesperrt_bis"]:
                g["gesperrt_bis"][schl] = (jetzt + dt.timedelta(hours=SPERRE_STUNDEN)).strftime("%Y-%m-%d %H:00")
                g["sperren_gesamt"] += 1
                g["letzte"][schl] = []
                chat(a, zeit_, "Alle", f"Achtung: {schl.replace('USDT|', ' ').upper()} ist 24 Stunden fuer alle gesperrt - "
                     f"{GEMEINSAM_VERLUSTE} unserer letzten {GEMEINSAM_N} Trades dort waren Verluste.", "sperre")
    gemeinsam_buchen(neue_trades)
    erfahrung_lernen(a, neue_trades)
    bewertet = sorted((x for x in neue_trades if x[1].get("r") is not None and not x[0].get("team")),
                      key=lambda x: x[1]["r"])
    for b, t in ([bewertet[-1]] if bewertet and bewertet[-1][1]["r"] >= 1 else []) + \
                ([bewertet[0]] if bewertet and bewertet[0][1]["r"] <= -0.6 else []):
        chat(a, zeit_, b.get("spitzname", "?"), f"{'Gut' if t['r'] > 0 else 'Schlecht'} getradet ({t['r']:+.1f}R): "
             f"{t['klasse']} {'SHORT' if t['short'] else 'LONG'} {t['asset'].replace('USDT', '')}, Phase {t.get('phase')}, "
             f"{t['grund']}. Steht jetzt im Erfahrungsbuch fuers Team.", "tipp" if t["r"] > 0 else "fehler")
    stimmen = {}
    for b in [b for b in a["bots"] if b.get("team") and neu_4h]:
        vorher = b["anzahl_trades"]
        team_lern_lauf(b, a, kerzen, kerzen_1d, signale, set(sperre_news), set(g["gesperrt_bis"]), fb, zeit_)
        neu_t = b["trades"][len(b["trades"]) - min(b["anzahl_trades"] - vorher, len(b["trades"])):]
        gemeinsam_buchen([(b, t) for t in neu_t])
        neue_trades += [(b, t) for t in neu_t]
    if stimmen:
        chat(a, zeit_, "Team", "Die Besten sind sich einig bei: " + ", ".join(
            f"{c.replace('USDT', '')} {s.upper()} (Gewicht {n}: {', '.join(namen[:4])})"
            for c, (s, n, namen) in sorted(stimmen.items(), key=lambda kv: -kv[1][1])[:5]) + ".", "team")
    gute = sorted([x for x in neue_trades if x[1]["ergebnis"] > 0], key=lambda x: -x[1]["ergebnis"])[:3]
    schlechte = sorted([x for x in neue_trades if x[1]["ergebnis"] <= 0], key=lambda x: x[1]["ergebnis"])[:3]
    for b, t in gute + schlechte:
        seite = "SHORT" if t["short"] else "LONG"
        if t["ergebnis"] > 0:
            chat(a, zeit_, b.get("spitzname", "?"), f"{t['asset'].replace('USDT', '')} {seite} mit {_pz(t['ergebnis'])} "
                 f"({t.get('gewinn', 0):+.2f}) geschlossen. Tipp an alle: {tipp_zu(t)}", "gewinn")
        else:
            chat(a, zeit_, b.get("spitzname", "?"), f"{t['asset'].replace('USDT', '')} {seite} {_pz(t['ergebnis'])} "
                 f"({t['grund']}). Mein Fehler: {tipp_zu(t)}", "fehler")
    for b in a["bots"]:
        if b["wert"] >= ZIEL and not b["ziel_erreicht"]:
            b["ziel_erreicht"] = stunde
            a["ziel"].append({"name": name_von(b), "zeit": stunde, "wert": round(b["wert"], 2)})
            chat(a, zeit_, b.get("spitzname", "?"), f"ZIEL ERREICHT: {b['wert']:,.0f} - aus 1.000 wurden 10.000!", "ziel")
    if normale and neu_4h:
        bester = max(normale, key=lambda b: b["wert"] / b["start"])
        if bester["wert"] != bester["start"]:
            chat(a, zeit_, bester.get("spitzname", "?"), f"Ich liege vorn mit {_pz(bester['wert'] / bester['start'] - 1)}. "
                 f"Mein Rezept: {bester['klasse']} {bester['seite'].upper()}, Ausstieg {ausstieg(bester)}, "
                 f"{bester.get('richtig', 0)} richtige und {bester.get('falsch', 0)} falsche Entscheidungen.", "tipp")
    if echter_lauf:
        try:
            firma_aufbauen(a, labor_laden(), jetzt, stunde, start_kapital)
        except Exception as x:
            a.setdefault("fehler", []).append(f"Firma: {x}")
    firma_lauf(a, kerzen, kerzen_1d, kerzen_1h, signale, set(g["gesperrt_bis"]), zeugnis, sperre_n, alt_long_sperre,
               neu_4h, neu_1d, stunde)
    if fb is not None and neu_4h:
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
        chat(a, stunde, tp.get("spitzname") or "?", f"Ich bin pleite (Endwert {tp['endwert']:.0f}). Mein Rat an euch: "
             f"{'; '.join(tp['fehler'][:2]) or 'zu viel Risiko'}.", "tod")
        chat(a, stunde, neu_.get("spitzname", "?"), f"Ich uebernehme als Erbe von {tp.get('spitzname')}: {neu_['klasse']} "
             f"{neu_['seite'].upper()}, Ausstieg {ausstieg(neu_)}. Lehren: {'; '.join(neu_['lehren'][-2:]) or '-'}", "neu")
        if friedhof_datei:
            with open(friedhof_datei, "a", encoding="utf-8") as f:
                f.write(f"{stunde} UTC  GESTORBEN: {tp['name']} - Endwert {tp['endwert']:.2f} (Hoch {tp['hoch']:.2f}), "
                        f"{tp['trades']} Trades, {tp['liquidationen']} Liquidationen, {tp['fehlausbrueche']} Fehlausbrueche\n"
                        f"    Fehler: {'; '.join(tp['fehler']) or '-'}\n"
                        f"    Nachfolger: {tp['nachfolger']}\n    Lehren: {'; '.join(neu_['lehren']) or '-'}\n")
    a["reife"] = echtgeld_reife(a, jetzt)
    alt_sb = a.get("schatten_bilanz") or {}
    a["schatten_bilanz"] = schatten_bilanz(a)
    sb_ = a["schatten_bilanz"]
    if sb_ and neu_4h and sb_["trades"] > alt_sb.get("trades", 0):
        diff = sb_["schatten_wert"] - sb_["echt_wert"]
        chat(a, zeit_, "Schatten-Check", f"Die Long-Bots haben ohne Marktfilter (nur zur Probe, ohne Geld) {sb_['trades']} Trades "
             f"gemacht: {sb_['richtig']} richtig, {sb_['falsch']} falsch. Ohne Filter staenden sie {abs(diff):,.0f} "
             f"{'besser' if diff > 0 else 'schlechter'} da - der Filter hat bisher {'gekostet' if diff > 0 else 'geschuetzt'}.", "tipp")
    if a.get("tipp_bilanz"):
        top = sorted(a["tipp_bilanz"].items(), key=lambda kv: -tipp_gewicht(a, kv[0]))[:3]
        if any(g + s_ for _, (g, s_) in top) and a["laeufe"] % 6 == 0:
            chat(a, stunde, "Team", "Auf diese Tipps hoere ich am meisten: " + ", ".join(
                f"{n} ({g} gut / {s_} schlecht)" for n, (g, s_) in top) + ".", "team")
    a["stunde"] = stunde
    if neu_4h or neu_1h or neue_trades:
        a["laeufe"] += 1
    for b in a["bots"]:
        b["wert"] = wert(b)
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
