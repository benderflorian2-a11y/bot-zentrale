"""ChatGPT als Ideengeber fuer das Strategie-Labor (laeuft taeglich vor dem Labor, NUR SPIELGELD).
Holt per OpenAI-API 10 neue Strategie-Rezepte, prueft sie auf erlaubte Bausteine und speichert sie in
ideen_chatgpt.json. Das Labor testet jede Idee an 2018-2026 - nur was besteht, kommt in die Arena.
ChatGPT entscheidet also nie selbst ueber Trades. Kosten: genau 1 Anfrage pro Tag, Antwort begrenzt.
Schluessel nur als GitHub-Secret OPENAI_API_KEY (nie im Code). Ohne Schluessel passiert nichts."""
import datetime as dt, json, os, re, sys
import labor as L
from kern import strategiebibliothek as sb

DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ideen_chatgpt.json")
MODELLE = ["gpt-5.4-mini", "gpt-5-mini", "gpt-4.1-mini", "gpt-4o-mini"]   # erstes verfuegbares, guenstiges Modell
MAX_ANTWORT = 6000

def _param_namen():
    return {k.__name__: sorted(k.GITTER[0].keys()) for k in sb.ALLE}

def bereinigen(r):
    """Nur erlaubte Bausteine, Werte in den Grenzen des Labors. -> Rezept oder None."""
    namen = _param_namen()
    def strat(klasse, p):
        if klasse not in namen or not isinstance(p, dict):
            return None
        out = {}
        for k in namen[klasse]:
            v = p.get(k, sb.__dict__[klasse].GITTER[0][k])
            try:
                v = float(v)
            except Exception:
                return None
            lo, hi = L.GRENZEN.get(k, (v, v))
            v = min(hi, max(lo, v))
            out[k] = int(round(v)) if isinstance(sb.__dict__[klasse].GITTER[0][k], int) else round(v, 2)
        return out
    p = strat(r.get("klasse"), r.get("p", {}))
    if p is None:
        return None
    f = r.get("filter")
    if f:
        fp = strat(f.get("klasse"), f.get("p", {})) if isinstance(f, dict) else None
        f = {"klasse": f["klasse"], "p": fp} if fp is not None else None
    ph = r.get("phasen")
    ph = tuple(x for x in ph if x in ("auf", "ab", "seit")) if isinstance(ph, (list, tuple)) else None
    def naechster(liste, v, std):
        try:
            return min(liste, key=lambda x: abs(x - float(v)))
        except Exception:
            return std
    return {"klasse": r["klasse"], "p": p, "seite": r.get("seite") if r.get("seite") in ("long", "short") else "long",
            "kerze": r.get("kerze") if r.get("kerze") in ("4h", "1d") else "4h", "filter": f,
            "phasen": ph or None, "stop_atr": round(min(4.0, max(0.8, float(r.get("stop_atr") or 2.5))), 1),
            "ausstieg": r.get("ausstieg") if r.get("ausstieg") in L.AUSSTIEGE else "ohne",
            "hebel": naechster(L.HEBEL, r.get("hebel", 3), 3), "risiko": naechster(L.RISIKO, r.get("risiko", 5), 5),
            "offen": naechster(L.OFFEN, r.get("offen", 30), 30),
            "markt": r.get("markt") if r.get("markt") in L.MARKT else None}

def auftrag():
    """Der Text an ChatGPT: Bausteine, aktueller Stand, Ergebnisse seiner letzten Ideen (damit er dazulernt)."""
    namen = _param_namen()
    stand = ""
    try:
        lab = json.load(open(L.DATEI, encoding="utf-8"))
        stand = "\n".join(f"- {x['robust']:+.0%}/Jahr robust: {x['beschreibung']}" for x in lab["rezepte"][:6])
        alt = lab.get("chatgpt", [])
        if alt:
            stand += "\n\nDeine letzten Ideen im Test (Training 2018-24 / Pruefung 2025-26):\n" + "\n".join(
                f"- {'BESTANDEN' if x['geprueft'] else 'durchgefallen'}: {x['train']['jahr']:+.0%} / "
                f"{x['test']['jahr']:+.0%}, Rueckgang {min(x['train']['dd'], x['test']['dd']):.0%} - {x['beschreibung']}"
                for x in alt[:10])
    except Exception:
        pass
    try:
        buch = open(os.path.join(os.path.dirname(L.DATEI), "STRATEGIE.md"), encoding="utf-8").read()[:5000]
    except Exception:
        buch = ""
    return f"""Du bist Strategie-Entwickler in einem Team aus Krypto-Trading-Bots (nur Spielgeld, Binance-Kerzen,
30 grosse Coins, Long und Short, Hebel). Unser Labor testet jedes Rezept an 2018-2024 (Training) und 2025-2026
(Pruefung, ungesehen). Bestanden = in beiden Zeitraeumen Gewinn und nie mehr als 85 % Rueckgang. Gezaehlt wird
echtes Geldwachstum mit Zinseszins.

Bausteine (nur diese!):
- klasse und optional filter (beide muessen zustimmen), mit Parametern: {json.dumps(namen)}
  Grenzen: {json.dumps(L.GRENZEN)}
- seite long/short, kerze 4h/1d, phasen Liste aus auf/ab/seit oder null (alle)
- markt: null/"angst"/"btc"/"beide" (Long-Pause bei Fear&Greed < 25 bzw. fallendem Bitcoin)
- stop_atr 0.8-4, ausstieg {L.AUSSTIEGE}, hebel {L.HEBEL}, risiko % {L.RISIKO}, offen % {L.OFFEN}

Bisher beste Rezepte des Labors:
{stand or '-'}

Aktuelles Strategie-Buch (Auszug):
{buch}

Aufgabe: Erfinde 10 NEUE Rezepte, die sich von den bisherigen deutlich unterscheiden - auch Kombinationen,
die es so wohl noch nicht gibt, und mindestens 3 Short-Rezepte fuer fallende Maerkte. Lerne aus den
Ergebnissen deiner letzten Ideen. Erfinde keine Testergebnisse.
Antworte NUR mit JSON: {{"ideen": [{{"rezept": {{"klasse": ..., "p": {{...}}, "seite": ..., "kerze": ...,
"filter": null oder {{"klasse": ..., "p": {{...}}}}, "phasen": ..., "markt": ..., "stop_atr": ..., "ausstieg": ...,
"hebel": ..., "risiko": ..., "offen": ...}}, "begruendung": "1-2 Saetze auf Deutsch"}}]}}"""

def openai(pfad, daten=None, schluessel=None):
    import requests
    kopf = {"Authorization": f"Bearer {schluessel}", "Content-Type": "application/json"}
    url = "https://api.openai.com/v1/" + pfad
    r = requests.post(url, headers=kopf, json=daten, timeout=180) if daten else requests.get(url, headers=kopf, timeout=60)
    r.raise_for_status()
    return r.json()

def modell_waehlen(schluessel):
    wunsch = os.environ.get("OPENAI_MODEL")
    if wunsch:
        return wunsch
    da = {m["id"] for m in openai("models", schluessel=schluessel).get("data", [])}
    return next((m for m in MODELLE if m in da), None)

def antwort_lesen(text):
    m = re.search(r"\{.*\}", text, re.S)
    roh = json.loads(m.group(0) if m else text)
    ideen = []
    for x in roh.get("ideen", [])[:12]:
        r = bereinigen(x.get("rezept", {}) if isinstance(x, dict) else {})
        if r:
            ideen.append({"rezept": r, "begruendung": str(x.get("begruendung", ""))[:300]})
    return ideen

def main():
    schluessel = os.environ.get("OPENAI_API_KEY")
    if not schluessel:
        print("Kein OPENAI_API_KEY gesetzt - ChatGPT-Ideen uebersprungen.")
        return
    try:
        modell = modell_waehlen(schluessel)
        if not modell:
            print("Kein passendes Modell gefunden - uebersprungen.")
            return
        antwort = openai("chat/completions", {"model": modell, "max_completion_tokens": MAX_ANTWORT,
                                              "messages": [{"role": "user", "content": auftrag()}]}, schluessel)
        ideen = antwort_lesen(antwort["choices"][0]["message"]["content"])
        nutzung = antwort.get("usage", {})
    except Exception as x:
        print("ChatGPT-Anfrage fehlgeschlagen:", str(x)[:200])     # nie den Schluessel ausgeben
        return
    erg = {"datum": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), "modell": modell,
           "tokens": nutzung.get("total_tokens"), "ideen": ideen}
    with open(DATEI, "w", encoding="utf-8") as f:
        json.dump(erg, f, ensure_ascii=False, indent=1)
    print(f"{len(ideen)} gueltige Ideen von {modell} gespeichert ({nutzung.get('total_tokens')} Tokens).")

if __name__ == "__main__":
    main()
