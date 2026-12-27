"""Strategie-Labor (NUR RECHNUNG, sendet nie Orders) - laeuft woechentlich in der Cloud:  python labor.py
Die Bots entwickeln hier gemeinsam neue Strategien, die es so noch nicht gab (Evolution / genetischer Algorithmus):

  Rezept (Gene) = Einstiegs-Strategie + optionaler zweiter Strategie als Filter (beide muessen "drin" sein)
                  + Long/Short + Kerzenlaenge (4 Std./Tag) + erlaubte Marktphasen + Stop-Abstand + Ausstieg
                  + Hebel + Risiko je Trade (1 bis 100 % des Kontos).
  Start-Bevoelkerung = die Rezepte aller Arena-Bots (ihre Live-Erfahrung) + die besten Rezepte der letzten Woche
                  + Zufall. Jede Generation: die Besten werden gekreuzt und veraendert (Mutation).
  Fitness       = echtes Geldverdienen: Konto 1.000 mit Zinseszins ueber alle 30 Coins gleichzeitig
                  (Risiko-Gen je Trade, hoechstens 100 % offenes Risiko). Wer unter 100 faellt, ist pleite.
  Training      = 2018 bis 2024. Pruefung = 2025 bis heute (Daten, die die Evolution NIE gesehen hat).
                  Bewertung = das SCHLECHTERE der beiden Jahresergebnisse -> Glueckstreffer fallen raus.

Ehrliche Grenzen: Vergangenheit ist keine Garantie. Wer tausende Rezepte testet, findet auch zufaellig gute -
darum die getrennte Pruefzeit und danach die Live-Probe in der Arena, bevor der Team-Bot ein Rezept nutzt.
Ergebnis: labor_ergebnis.json (die Arena tauscht damit ihre schwaechsten Bots aus)."""
import datetime as dt, gzip, json, math, os, random, sys, time
import historie as h
from kern import strategiebibliothek as sb, indikatoren as ind

DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "labor_ergebnis.json")
TRAIN_ENDE = int(dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
KLASSEN = [k.__name__ for k in sb.ALLE]
GRENZEN = {"stop": (0.03, 0.30), "l": (20, 400), "n": (5, 200), "m": (0.5, 100), "rsi": (5, 45), "k": (0.8, 4.0),
           "f": (1.2, 6.0), "eff": (0.05, 0.8), "w": (3, 50)}
HEBEL = [1, 2, 3, 5, 10]
RISIKO = [1, 2, 3, 5, 8, 12, 20, 30, 50, 75, 100]
OFFEN = [5, 10, 20, 30, 50, 100]
MARKT = [None, "angst", "btc", "beide"]  # Long-Pause bei extremer Angst (Fear & Greed < 25) / bei fallendem Bitcoin       # hoechstens so viel % des Kontos gleichzeitig im Risiko (Coins fallen oft gemeinsam)
AUSSTIEGE = ["ohne", "TP1R", "TP2R", "TP3R", "TP5R", "Sichern", "Sichern2", "Nachziehen"]
PHASEN = [None, ("auf",), ("ab",), ("seit",), ("auf", "seit"), ("ab", "seit"), ("auf", "ab")]
KOSTEN = 0.001
MAX_RUECKGANG = 0.85     # wer zwischendurch mehr als 85 % verliert, besteht nicht (praktisch pleite)

# ---------- Rezepte (Gene) ----------
def zufalls_param(klasse, rng):
    p = dict(rng.choice(sb.__dict__[klasse].GITTER))
    return param_mutieren(klasse, p, rng) if rng.random() < 0.5 else p

def param_mutieren(klasse, p, rng):
    neu = {}
    for k, v in p.items():
        lo, hi = GRENZEN.get(k, (v * 0.5, v * 2))
        if klasse == "VolaAusbruch" and k == "m":
            lo, hi = 0.5, 3.0
        x = min(hi, max(lo, v * rng.uniform(0.7, 1.3)))
        neu[k] = int(round(x)) if isinstance(v, int) else round(x, 2)    # grob gerundet -> Signale wiederverwendbar
    return neu

def zufalls_rezept(rng):
    k = rng.choice(KLASSEN)
    r = {"klasse": k, "p": zufalls_param(k, rng), "seite": rng.choice(["long", "short"]), "kerze": rng.choice(["4h", "1d"]),
         "filter": None, "phasen": rng.choice(PHASEN), "stop_atr": round(rng.uniform(1.0, 4.0), 1),
         "ausstieg": rng.choice(AUSSTIEGE), "hebel": rng.choice(HEBEL), "risiko": rng.choice(RISIKO),
         "offen": rng.choice(OFFEN), "markt": rng.choice(MARKT)}
    if rng.random() < 0.4:
        f = rng.choice(KLASSEN)
        r["filter"] = {"klasse": f, "p": zufalls_param(f, rng)}
    return r

def mutieren(r, rng):
    r = json.loads(json.dumps(r))
    r.setdefault("offen", 30)
    r.setdefault("markt", None)
    wahl = rng.choice(["p", "p", "filter", "phasen", "stop", "ausstieg", "hebel", "risiko", "risiko", "offen", "markt",
                       "seite", "kerze", "klasse"])
    if wahl == "p":
        r["p"] = param_mutieren(r["klasse"], r["p"], rng)
    elif wahl == "filter":
        if r["filter"] and rng.random() < 0.4:
            r["filter"] = None
        elif r["filter"] and rng.random() < 0.5:
            r["filter"]["p"] = param_mutieren(r["filter"]["klasse"], r["filter"]["p"], rng)
        else:
            f = rng.choice(KLASSEN)
            r["filter"] = {"klasse": f, "p": zufalls_param(f, rng)}
    elif wahl == "phasen":
        r["phasen"] = rng.choice(PHASEN)
    elif wahl == "stop":
        r["stop_atr"] = round(min(4.0, max(0.8, r["stop_atr"] * rng.uniform(0.7, 1.3))), 1)
    elif wahl == "ausstieg":
        r["ausstieg"] = rng.choice(AUSSTIEGE)
    elif wahl == "hebel":
        r["hebel"] = rng.choice(HEBEL)
    elif wahl == "risiko":
        i = RISIKO.index(r["risiko"]) if r["risiko"] in RISIKO else 3
        r["risiko"] = RISIKO[min(len(RISIKO) - 1, max(0, i + rng.choice([-2, -1, 1, 2])))]
    elif wahl == "markt":
        r["markt"] = rng.choice(MARKT)
    elif wahl == "seite":
        r["seite"] = "short" if r["seite"] == "long" else "long"
    elif wahl == "offen":
        i = OFFEN.index(r["offen"]) if r["offen"] in OFFEN else 3
        r["offen"] = OFFEN[min(len(OFFEN) - 1, max(0, i + rng.choice([-1, 1])))]
    elif wahl == "kerze":
        r["kerze"] = "1d" if r["kerze"] == "4h" else "4h"
    else:
        r["klasse"] = rng.choice(KLASSEN)
        r["p"] = zufalls_param(r["klasse"], rng)
    return r

def kreuzen(a, b, rng):
    return {k: json.loads(json.dumps(a[k] if rng.random() < 0.5 else b.get(k, a[k]))) for k in a} | \
           {"p": json.loads(json.dumps(a["p"])), "klasse": a["klasse"]}    # Einstieg bleibt als Paar zusammen

def rid(r):
    """Eindeutige Kennung eines Rezepts."""
    f = r.get("filter")
    return "|".join([r["seite"], r["kerze"], r["klasse"], ",".join(f"{k}={v}" for k, v in sorted(r["p"].items())),
                     (f["klasse"] + ":" + ",".join(f"{k}={v}" for k, v in sorted(f["p"].items()))) if f else "-",
                     "+".join(r["phasen"]) if r.get("phasen") else "alle", f"stop{r['stop_atr']}", r["ausstieg"],
                     f"{r['hebel']}x", f"{r['risiko']}%", f"offen{r.get('offen', 30)}%", f"markt-{r.get('markt')}"])

def ausstieg_regeln(name):
    """-> (tp_r, sichern, nachziehen)"""
    if name.startswith("TP"):
        return float(name[2:-1]), None, False
    return None, {"Sichern": [4, 2], "Sichern2": [2, 1]}.get(name), name == "Nachziehen"

def beschreibung(r):
    f = r.get("filter")
    teile = [f"{'SHORT' if r['seite'] == 'short' else 'LONG'} {r['klasse']}({', '.join(f'{k}={v}' for k, v in r['p'].items())})"]
    if f:
        teile.append(f"nur wenn auch {f['klasse']}({', '.join(f'{k}={v}' for k, v in f['p'].items())}) zustimmt")
    teile.append("Tageskerzen" if r["kerze"] == "1d" else "4-Std.-Kerzen")
    if r.get("phasen"):
        teile.append("nur Phase " + "/".join(r["phasen"]))
    if r.get("markt") and r["seite"] == "long":
        teile.append({"angst": "Pause bei extremer Angst", "btc": "Pause wenn Bitcoin faellt",
                      "beide": "Pause bei extremer Angst oder fallendem Bitcoin"}[r["markt"]])
    teile.append(f"Stop {r['stop_atr']} ATR, Ausstieg {r['ausstieg']}, {r['hebel']}x Hebel, {r['risiko']} % Risiko je Trade, hoechstens {r.get('offen', 30)} % gleichzeitig")
    return ", ".join(teile)

# ---------- Rechnen ----------
class Rechner:
    def __init__(self, kerzen, fng=None):
        self.kerzen = kerzen                     # {"4h": {coin: kz}, "1d": {...}}
        self.fng = fng or {}                     # Tag -> Fear & Greed
        btc = kerzen.get("1d", {}).get("BTCUSDT")
        self.btc_ab = {}
        if btc:
            for i in range(len(btc["t"])):
                self.btc_ab[btc["t"][i] // 86400000] = h.phase(btc["c"], i, 20) == "ab"
        self.sig, self.atr, self.phase = {}, {}, {}
        for kz_name, alle in kerzen.items():
            n = 480 // (24 if kz_name == "1d" else 4)
            for c, kz in alle.items():
                self.atr[(kz_name, c)] = ind.atr(kz["h"], kz["l"], kz["c"])
                self.phase[(kz_name, c)] = [h.phase(kz["c"], i, n) for i in range(len(kz["c"]))]

    def signale(self, kz_name, klasse, p, short):
        key = (kz_name, klasse, tuple(sorted(p.items())), short)
        if key not in self.sig:
            if len(self.sig) > 400:                                   # Speicher begrenzen
                self.sig.pop(next(iter(self.sig)))
            self.sig[key] = {c: bytearray(h.signale(klasse, p, kz, short)) for c, kz in self.kerzen[kz_name].items()}
        return self.sig[key]

    def trades(self, r):
        """Alle Trades eines Rezepts: (t_ein, t_aus, R, coin)."""
        kz_name, short = r["kerze"], r["seite"] == "short"
        std = 24 if kz_name == "1d" else 4
        finanz = 0.0000125 * std
        a = self.signale(kz_name, r["klasse"], r["p"], short)
        f = self.signale(kz_name, r["filter"]["klasse"], r["filter"]["p"], short) if r.get("filter") else None
        tp_r, sichern, nachziehen = ausstieg_regeln(r["ausstieg"])
        hebel, lang, phasen = r["hebel"], not short, r.get("phasen")
        mk = r.get("markt") if lang else None
        def markt_ok(ms, coin):
            tag = ms // 86400000 - 1                                  # Lage vom Vortag (wie live)
            if mk in ("angst", "beide") and self.fng.get(tag, 50) < 25:
                return False
            if mk in ("btc", "beide") and coin != "BTCUSDT" and self.btc_ab.get(tag, False):
                return False
            return True
        alle = []
        for c, kz in self.kerzen[kz_name].items():
            sa, sf = a[c], (f[c] if f else None)
            cl, o, hi, lo, t = kz["c"], kz["o"], kz["h"], kz["l"], kz["t"]
            atr, ph = self.atr[(kz_name, c)], self.phase[(kz_name, c)]
            pos, gesperrt = None, False
            for i in range(1, len(cl)):
                drin = sa[i] and (sf is None or sf[i])
                if pos:
                    ende, stop_getroffen = None, False
                    if lang and lo[i] <= pos[2]:
                        ende, stop_getroffen = min(o[i], pos[2]), True
                    elif not lang and hi[i] >= pos[2]:
                        ende, stop_getroffen = max(o[i], pos[2]), True
                    elif tp_r:
                        ziel = pos[0] * (1 + tp_r * pos[1]) if lang else pos[0] * (1 - tp_r * pos[1])
                        if (lang and hi[i] >= ziel) or (not lang and lo[i] <= ziel):
                            ende = max(o[i], ziel) if lang else min(o[i], ziel)
                    if ende is None and nachziehen:
                        if lang and hi[i] >= pos[0] * (1 + pos[1]):
                            pos[2] = max(pos[2], hi[i] * (1 - pos[1]))
                        elif not lang and lo[i] <= pos[0] * (1 - pos[1]):
                            pos[2] = min(pos[2], lo[i] * (1 + pos[1]))
                    if ende is None and sichern:
                        a_, b_ = sichern
                        if lang and hi[i] >= pos[0] * (1 + a_ * pos[1]):
                            pos[2] = max(pos[2], pos[0] * (1 + b_ * pos[1]))
                        elif not lang and lo[i] <= pos[0] * (1 - a_ * pos[1]):
                            pos[2] = min(pos[2], pos[0] * (1 - b_ * pos[1]))
                    if ende is None and not drin:
                        ende = cl[i]
                    pos[4] += 1
                    if ende is not None:
                        bew = (ende / pos[0] - 1) if lang else (1 - ende / pos[0])
                        if bew <= -0.9 / hebel:
                            bew = -1.0 / hebel                       # Liquidation: Einsatz weg
                        alle.append((pos[3], t[i], (bew - 2 * KOSTEN - pos[4] * finanz) / pos[1], c))
                        gesperrt, pos = stop_getroffen, None
                        continue
                if not drin:
                    gesperrt = False
                elif (pos is None and not gesperrt and atr[i] and ph[i] and (not phasen or ph[i] in phasen)
                      and (not mk or markt_ok(t[i], c))):
                    rr = min(r["stop_atr"] * atr[i] / cl[i], 0.6 * 0.9 / hebel)
                    pos = [cl[i], rr, cl[i] * (1 - rr) if lang else cl[i] * (1 + rr), t[i], 0]
        return alle

def konto(trades, risiko, von=None, bis=None, start=1000.0, max_offen=100):
    """Zinseszins-Konto ueber alle Coins gleichzeitig: je Trade risiko % des aktuellen Kontos, offenes Risiko
    hoechstens 100 %. -> dict mit Endwert, Jahresrendite, groesstem Rueckgang, Trades, pleite."""
    tr = [x for x in trades if (von is None or x[0] >= von) and (bis is None or x[0] < bis)]
    if not tr:
        return {"end": start, "jahr": 0.0, "dd": 0.0, "trades": 0, "pleite": False, "treffer": None}
    ereignisse = sorted([(x[0], 1, j) for j, x in enumerate(tr)] + [(x[1], 0, j) for j, x in enumerate(tr)])
    geld, offen, einsatz, hoch, dd, pleite = start, 0.0, {}, start, 0.0, False
    f = risiko / 100
    for zeit, art, j in ereignisse:
        if art == 1:                                                   # Einstieg
            betrag = geld * f
            if offen + betrag <= geld * max_offen / 100 + 1e-9 and betrag > 0.5:
                einsatz[j] = betrag
                offen += betrag
        elif j in einsatz:                                             # Ausstieg
            b = einsatz.pop(j)
            offen -= b
            geld = max(0.0, geld + b * max(tr[j][2], -1.0 / max(f, 1e-9)))
            hoch = max(hoch, geld)
            dd = min(dd, geld / hoch - 1)
            if geld < 0.1 * start:
                pleite = True
                break
    t0, t1 = tr[0][0], max(x[1] for x in tr)
    jahre = max((t1 - t0) / (365.25 * 86400000), 0.25)
    jahr = (max(geld, 1e-6) / start) ** (1 / jahre) - 1 if not pleite else -1.0
    return {"end": round(geld, 2), "jahr": round(jahr, 4), "dd": round(dd, 4), "trades": len(tr), "pleite": pleite,
            "treffer": round(sum(1 for x in tr if x[2] > 0) / len(tr), 3)}

def bewerten(rechner, r):
    tr = rechner.trades(r)
    mo = r.get("offen", 30)
    train = konto(tr, r["risiko"], bis=TRAIN_ENDE, max_offen=mo)
    test = konto(tr, r["risiko"], von=TRAIN_ENDE, max_offen=mo)
    ok = (not train["pleite"] and not test["pleite"] and train["trades"] >= 60 and test["trades"] >= 15)
    robust = min(train["jahr"], test["jahr"]) if ok else -1.0 - (0 if train["pleite"] else 0.5 * (train["trades"] < 60))
    fit = train["jahr"] if not train["pleite"] and train["trades"] >= 60 else -1.0
    return {"rezept": r, "id": rid(r), "train": train, "test": test, "robust": round(robust, 4), "fit": round(fit, 4),
            "geprueft": ok and test["jahr"] > 0 and train["jahr"] > 0 and min(train["dd"], test["dd"]) > -MAX_RUECKGANG}

# ---------- Evolution ----------
def start_bevoelkerung(seeds, n, rng):
    pop, gesehen = [], set()
    for r in seeds:
        r = {"markt": None, "offen": 30, **r}
        if rid(r) not in gesehen:
            pop.append(r)
            gesehen.add(rid(r))
    while len(pop) < n:
        r = zufalls_rezept(rng)
        if rid(r) not in gesehen:
            pop.append(r)
            gesehen.add(rid(r))
    return pop[:max(n, len(seeds))]

def evolution(rechner, seeds, minuten, pop_n=60, elite=12, seed=1, log=print):
    rng = random.Random(seed)
    ende = time.time() + minuten * 60
    archiv = {}                                                         # id -> Bewertung (alles Getestete)
    def wert(r):
        k = rid(r)
        if k not in archiv:
            try:
                archiv[k] = bewerten(rechner, r)
            except Exception as x:
                archiv[k] = {"rezept": r, "id": k, "robust": -9, "fit": -9, "geprueft": False, "fehler": str(x)}
        return archiv[k]
    pop = start_bevoelkerung(seeds, pop_n, rng)
    gen = 0
    while time.time() < ende:
        gen += 1
        bew = sorted((wert(r) for r in pop), key=lambda e: -e["fit"])
        beste = bew[:elite]
        top = max(archiv.values(), key=lambda e: e["robust"])
        log(f"Generation {gen}: {len(archiv)} Rezepte getestet, bestes Training {beste[0]['fit']:+.1%}/Jahr, "
            f"bestes robust {top['robust']:+.1%}/Jahr ({top['id']})")
        neu = [e["rezept"] for e in beste]
        ids = {rid(r) for r in neu}
        versuche = 0
        while len(neu) < pop_n and versuche < pop_n * 20:
            versuche += 1
            turnier = lambda: max(rng.sample(bew, min(4, len(bew))), key=lambda e: e["fit"])["rezept"]
            kind = kreuzen(turnier(), turnier(), rng) if rng.random() < 0.6 else json.loads(json.dumps(turnier()))
            for _ in range(rng.choice([1, 1, 2, 3])):
                kind = mutieren(kind, rng)
            if rng.random() < 0.08:
                kind = zufalls_rezept(rng)                              # frisches Blut
            if rid(kind) not in ids:
                neu.append(kind)
                ids.add(rid(kind))
        pop = neu
    return archiv, gen

def arena_seeds(pfad):
    """Rezepte der Arena-Bots (Live-Erfahrung) und der Vorwoche als Startpunkt."""
    seeds = []
    try:
        st = json.load(open(pfad, encoding="utf-8"))
        bots = sorted([b for b in st["dauer_arena"]["bots"] if not b.get("team")], key=lambda b: -b["wert"] / b["start"])
        for b in bots:
            if b.get("rezept"):
                seeds.append(b["rezept"])
                continue
            aus = (f"TP{int(b['tp_r']) if float(b['tp_r']).is_integer() else b['tp_r']}R" if b.get("tp_r") else
                   "Sichern" if b.get("sichern") else "Nachziehen" if b.get("nachziehen") else "ohne")
            if aus not in AUSSTIEGE:
                aus = "ohne"
            seeds.append({"klasse": b["klasse"], "p": b["p"], "seite": b["seite"],
                          "kerze": "1d" if b.get("kerze") == "1d" else "4h", "filter": None, "phasen": None,
                          "stop_atr": b["stop_atr"], "ausstieg": aus,
                          "hebel": b["hebel"] if b["hebel"] in HEBEL else 3,
                          "risiko": min(RISIKO, key=lambda x: abs(x - b["risiko"])), "offen": 30})
    except Exception as x:
        print("Arena-Rezepte nicht lesbar:", x)
    try:
        alt = json.load(open(DATEI, encoding="utf-8"))
        seeds += [e["rezept"] for e in alt.get("rezepte", [])]
    except Exception:
        pass
    return seeds

def kerzen_laden(cache=None):
    if cache and os.path.exists(cache + "_4h.json.gz") and os.path.exists(cache + "_1d.json.gz"):
        return {"4h": json.load(gzip.open(cache + "_4h.json.gz", "rt")), "1d": json.load(gzip.open(cache + "_1d.json.gz", "rt"))}
    import historie_rechnen as hr
    k = {}
    for name, std in (("4h", 4), ("1d", 24)):
        k[name] = {}
        for c in hr.COINS:
            try:
                kz = hr.laden(c, std)
                if len(kz["c"]) > 300:
                    k[name][c] = kz
            except Exception as x:
                print(c, "Fehler:", x)
        print(f"{len(k[name])} Coins {name} geladen", flush=True)
        if cache:
            json.dump(k[name], gzip.open(cache + f"_{name}.json.gz", "wt"))
    return k

def angst_laden():
    """Fear-&-Greed-Verlauf seit 2018 (alternative.me, kostenlos). Ohne Daten: Markt-Gen wirkt nur ueber Bitcoin."""
    try:
        import requests
        d = requests.get("https://api.alternative.me/fng/", params={"limit": 0, "format": "json"}, timeout=30).json()["data"]
        return {int(x["timestamp"]) // 86400: int(x["value"]) for x in d}
    except Exception as x:
        print("Fear & Greed nicht geladen:", x)
        return {}

def main():
    minuten = float(os.environ.get("LABOR_MINUTEN", "240"))
    t0 = time.time()
    kerzen = kerzen_laden(os.environ.get("LABOR_CACHE"))
    rechner = Rechner(kerzen, angst_laden())
    seeds = arena_seeds(os.path.join(os.path.dirname(DATEI), "zustand.json"))
    try:                                                         # Ideen von ChatGPT: zuerst einzeln pruefen
        ideen = json.load(open(os.path.join(os.path.dirname(DATEI), "ideen_chatgpt.json"), encoding="utf-8"))
    except Exception:
        ideen = {}
    chatgpt = []
    for x in ideen.get("ideen", []):
        try:
            e = bewerten(rechner, x["rezept"])
            chatgpt.append({**e, "beschreibung": beschreibung(x["rezept"]), "begruendung": x.get("begruendung", ""),
                            "von": ideen.get("modell")})
            seeds.insert(0, x["rezept"])
        except Exception as fehler:
            print("ChatGPT-Idee nicht pruefbar:", fehler)
    if chatgpt:
        print(f"ChatGPT-Ideen: {sum(1 for c in chatgpt if c['geprueft'])} von {len(chatgpt)} bestanden", flush=True)
    print(f"{len(seeds)} Start-Rezepte aus Arena und Vorwoche", flush=True)
    archiv, gens = evolution(rechner, seeds, minuten - (time.time() - t0) / 60,
                             seed=int(time.time()), log=lambda s: print(s, flush=True))
    gut = sorted((e for e in archiv.values() if e.get("geprueft")), key=lambda e: -e["robust"])
    shorts = [e for e in gut if e["rezept"]["seite"] == "short"][:4]      # Spezialisten fuer fallende Maerkte
    gut = shorts + [e for e in gut if e not in shorts]
    vielfalt, rezepte = {}, []
    for e in gut:                                    # nicht 20x fast dasselbe: je Einstieg+Seite+Kerze hoechstens 2
        k = (e["rezept"]["klasse"], e["rezept"]["seite"], e["rezept"]["kerze"])
        if vielfalt.get(k, 0) >= 2:
            continue
        vielfalt[k] = vielfalt.get(k, 0) + 1
        rezepte.append({**e, "beschreibung": beschreibung(e["rezept"])})
        if len(rezepte) >= 20:
            break
    rezepte.sort(key=lambda e: -e["robust"])
    erg = {"version": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), "generationen": gens,
           "getestet": len(archiv), "geprueft": len(gut), "minuten": round((time.time() - t0) / 60),
           "training": "2018-01 bis 2024-12", "pruefung": "2025-01 bis heute", "rezepte": rezepte,
           "chatgpt": sorted(chatgpt, key=lambda e: -e["robust"]), "chatgpt_datum": ideen.get("datum")}
    with open(DATEI + ".tmp", "w", encoding="utf-8") as f:
        json.dump(erg, f, ensure_ascii=False, indent=1)
    os.replace(DATEI + ".tmp", DATEI)
    print(f"Fertig: {len(archiv)} Rezepte getestet, {len(gut)} bestanden auch die Pruefzeit, {len(rezepte)} gespeichert.")
    for e in rezepte[:5]:
        print(f"  {e['robust']:+.1%}/Jahr robust | Training {e['train']['jahr']:+.1%} Pruefung {e['test']['jahr']:+.1%} "
              f"| groesster Rueckgang {min(e['train']['dd'], e['test']['dd']):.0%} | {e['beschreibung']}")

if __name__ == "__main__":
    main()
