"""Nachrichtensystem: abrufen, analysieren, speichern, warnen und Kaeufe bei Risiken pausieren.

SCHUTZREGELN (koennen nur KAEUFE pausieren - nie kaufen, nie verkaufen, nie Risikogrenzen aendern):
  1. Termin: wichtiger Termin (FOMC, CPI, Arbeitsmarkt) von 12 h vorher bis 3 h danach -> keine Kaeufe.
  2. Risiko: BESTAETIGTE negative Meldung mit hoher Staerke zu BTC/Krypto in den letzten 24 h -> keine Kaeufe.
  3. Widerspruch: bestaetigte starke Meldungen in beide Richtungen in 24 h -> keine Kaeufe.
  4. Ausfall: weniger als 'min_quellen_ok' Quellen erfolgreich abgerufen -> Wartezustand, keine Kaeufe.
  Geruechte und unbestaetigte Meldungen werden gekennzeichnet und protokolliert, aendern aber nichts.
"""
import os, json, datetime as dt
from . import quellen as Q
from .analyse import cluster, eingepreist
from .meldung import jetzt

STANDARD = {"aktiv": False, "rss": Q.RSS_STANDARD, "finnhub": False, "alphavantage": False, "fred": False,
            "edgar_ciks": [], "edgar_user_agent": "", "min_quellen_ok": 2, "termin_vorher_h": 12,
            "termin_nachher_h": 3, "risiko_fenster_h": 24}

def _schluessel(name):
    v = os.environ.get(f"TRENDBOT_{name.upper()}_API_KEY")
    if v:
        return v
    try:
        import keyring
        return keyring.get_password(f"trendbot-{name}", "api_key")
    except Exception:
        return None

def abrufen(cfg, holen=None):
    """Ruft alle eingeschalteten Quellen ab. Rueckgabe: (meldungen, termine, status je Quelle)."""
    meldungen, termine, status = [], [], {}
    def versuch(name, fn):
        try:
            erg = fn()
            status[name] = {"ok": True, "zeit": jetzt().isoformat(), "anzahl": len(erg)}
            return erg
        except Exception as x:
            status[name] = {"ok": False, "zeit": jetzt().isoformat(), "fehler": str(x)[:200]}
            return []
    for feed in cfg.get("rss") or []:
        meldungen += versuch(feed["name"], lambda f=feed: Q.rss(f, holen))
    for name, fn in (("finnhub", Q.finnhub), ("alphavantage", Q.alphavantage)):
        if cfg.get(name):
            k = _schluessel(name)
            meldungen += versuch(name, (lambda f=fn, k=k: f(k, holen)) if k else
                                 (lambda: (_ for _ in ()).throw(Q.QuellenFehler("kein Schluessel"))))
    if cfg.get("edgar_ciks"):
        if cfg.get("edgar_user_agent"):
            meldungen += versuch("sec-edgar", lambda: Q.edgar(cfg["edgar_ciks"], cfg["edgar_user_agent"], holen))
        else:
            status["sec-edgar"] = {"ok": False, "zeit": jetzt().isoformat(), "fehler": "SEC verlangt edgar_user_agent mit Kontakt"}
    termine = versuch("termine", lambda: Q.termine(_schluessel("fred") if cfg.get("fred") else None, holen))
    return meldungen, termine, status

def lage_bewerten(cfg, meldungen, termine, status, zeitpunkt=None, preis_zu=None, preis_jetzt=None):
    """Rueckgabe: dict mit kauf_erlaubt, gruende, ereignisse, naechste_termine. Rein rechnerisch, testbar."""
    t = zeitpunkt or jetzt()
    gruende = []
    ok = sum(1 for n, s in status.items() if s.get("ok") and n != "termine")
    if ok < cfg.get("min_quellen_ok", 2):
        gruende.append(f"Wartezustand: nur {ok} Nachrichtenquelle(n) erreichbar (mind. {cfg.get('min_quellen_ok', 2)})")
    for termin in termine:
        tz = dt.datetime.fromisoformat(termin["zeit"])
        if termin["wichtigkeit"] == "hoch" and \
                -cfg.get("termin_nachher_h", 3) * 3600 <= (tz - t).total_seconds() <= cfg.get("termin_vorher_h", 12) * 3600:
            gruende.append(f"Termin: {termin['name']} um {tz:%d.%m. %H:%M} UTC ({termin['quelle']})")
    ereignisse = [e for e in cluster(meldungen) if e["assets"]]
    fenster = t - dt.timedelta(hours=cfg.get("risiko_fenster_h", 24))
    stark = {1: [], -1: []}
    for e in ereignisse:
        if preis_zu and preis_jetzt:
            e["eingepreist"] = eingepreist(e, preis_zu, preis_jetzt)
        z = dt.datetime.fromisoformat(e["veroeffentlicht"]) if e["veroeffentlicht"] else None
        if z and z >= fenster and e["status"] == "bestaetigt" and e["staerke"] == "hoch" and "BTC" in e["assets"]:
            stark[e["richtung"]].append(e)
    for e in stark[-1]:
        gruende.append(f"Risiko-Meldung (bestaetigt, {', '.join(e['quellen'])}): {e['titel'][:120]} "
                       f"[{', '.join(e['treffer'])}; {e['eingepreist']}]")
    if stark[1] and stark[-1]:
        gruende.append("Widerspruechliche bestaetigte Meldungen in beide Richtungen")
    kommend = sorted((x for x in termine if dt.datetime.fromisoformat(x["zeit"]) >= t), key=lambda x: x["zeit"])[:5]
    return {"kauf_erlaubt": not gruende, "gruende": gruende, "ereignisse": ereignisse, "naechste_termine": kommend,
            "quellen": status, "zeit": t.isoformat()}

def speichern(ordner, meldungen, lage):
    """Jede Meldung genau einmal (nach id) + jede Lagebewertung -> Grundlage fuer das Lernsystem."""
    pfad = os.path.join(ordner, "nachrichten.jsonl")
    bekannt = set()
    if os.path.exists(pfad):
        with open(pfad, encoding="utf-8") as f:
            bekannt = {json.loads(z)["id"] for z in f if z.strip()}
    with open(pfad, "a", encoding="utf-8") as f:
        for m in meldungen:
            if m.id not in bekannt:
                f.write(json.dumps(m.dict(), ensure_ascii=False) + "\n"); bekannt.add(m.id)
    with open(os.path.join(ordner, "nachrichten_lage.jsonl"), "a", encoding="utf-8") as f:
        kurz = {k: lage[k] for k in ("zeit", "kauf_erlaubt", "gruende")}
        kurz["ereignisse"] = [{k: e[k] for k in ("id", "titel", "quellen", "status", "richtung", "staerke",
                                                  "unsicherheit", "eingepreist", "veroeffentlicht")}
                              for e in lage["ereignisse"] if e["richtung"] is not None]
        kurz["quellen_ok"] = {n: s["ok"] for n, s in lage["quellen"].items()}
        f.write(json.dumps(kurz, ensure_ascii=False) + "\n")

def neue_warnungen(lage, gemeldet):
    """Texte fuer Telegram, jeweils nur einmal: neue Sperrgruende und kennzeichnungspflichtige Geruechte."""
    out = []
    for g in lage["gruende"]:
        if g not in gemeldet:
            out.append("Kaeufe pausiert - " + g); gemeldet.append(g)
    for e in lage["ereignisse"]:
        if e["status"] == "geruecht" and e["staerke"] == "hoch" and "BTC" in e["assets"] and e["id"] not in gemeldet:
            out.append(f"UNBESTAETIGT (keine Handelswirkung): {e['titel'][:120]} ({e['original_quelle']})")
            gemeldet.append(e["id"])
    del gemeldet[:-200]
    return out

def lage(einstellungen, ordner, holen=None, preis_zu=None, preis_jetzt=None):
    cfg = {**STANDARD, **(einstellungen.get("nachrichten") or {})}
    if not cfg.get("aktiv"):
        return None
    meldungen, termine, status = abrufen(cfg, holen)
    l = lage_bewerten(cfg, meldungen, termine, status, preis_zu=preis_zu, preis_jetzt=preis_jetzt)
    speichern(ordner, meldungen, l)
    return l
