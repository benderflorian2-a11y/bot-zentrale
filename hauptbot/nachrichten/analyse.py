"""Analyse: Dubletten, Originalquelle, Bestaetigung durch unabhaengige Quellen, Geruechte, eingepreist?"""
import datetime as dt
from .meldung import woerter

def cluster(meldungen, aehnlich=0.5, fenster_h=48):
    """Fasst gleiche/aehnliche Meldungen zusammen (Titel-Woerter, Jaccard >= 0,5, innerhalb 48 h)."""
    gesehen, gruppen = set(), []
    for m in sorted(meldungen, key=lambda x: x.veroeffentlicht or ""):
        if m.id in gesehen:                 # exakte Dublette
            continue
        gesehen.add(m.id)
        w = woerter(m.titel)
        for g in gruppen:
            t0, t1 = g["meldungen"][0].zeit(), m.zeit()
            nah = not (t0 and t1) or abs((t1 - t0).total_seconds()) <= fenster_h * 3600
            gw = g["woerter"]
            if nah and w and gw and len(w & gw) / len(w | gw) >= aehnlich:
                g["meldungen"].append(m); g["woerter"] |= w
                break
        else:
            gruppen.append({"meldungen": [m], "woerter": set(w)})
    return [bewerten(g["meldungen"]) for g in gruppen]

def bewerten(ms):
    """Ein Ereignis aus mehreren Meldungen: Original = niedrigste Stufe, dann frueheste Zeit."""
    original = min(ms, key=lambda m: (m.stufe, m.veroeffentlicht or "9"))
    quellen = sorted({m.quelle.split(":")[-1] for m in ms})
    richtungen = {m.richtung for m in ms if m.richtung is not None}
    widerspruch = len(richtungen) > 1
    primaer = original.stufe == 1
    if primaer or len(quellen) >= 2:
        status = "bestaetigt"
    elif any(m.geruecht for m in ms):
        status = "geruecht"
    else:
        status = "unbestaetigt"
    richtung = next(iter(richtungen)) if len(richtungen) == 1 else None
    staerke = max((m.staerke for m in ms), key=["keine", "mittel", "hoch"].index)
    unsicherheit = ("hoch" if widerspruch or status != "bestaetigt" else "niedrig" if primaer else "mittel")
    return {"id": original.id, "titel": original.titel, "url": original.url, "original_quelle": original.quelle,
            "quellen": quellen, "anzahl": len(ms), "veroeffentlicht": original.veroeffentlicht,
            "ereignisdatum": original.ereignisdatum, "assets": sorted({a for m in ms for a in m.assets}),
            "richtung": richtung, "staerke": staerke if richtung is not None else "keine",
            "treffer": sorted({t for m in ms for t in m.treffer}), "status": status, "widerspruch": widerspruch, "unsicherheit": unsicherheit,
            "eingepreist": "unbekannt"}

def eingepreist(ereignis, preis_zu, preis_jetzt, schwelle=0.03):
    """Ist die Kursbewegung seit Veroeffentlichung schon gross in Nachrichtenrichtung? Nur ein Hinweis."""
    if ereignis["richtung"] is None or not ereignis["veroeffentlicht"]:
        return "unbekannt"
    p0 = preis_zu(dt.datetime.fromisoformat(ereignis["veroeffentlicht"]))
    if not p0:
        return "unbekannt"
    bewegung = preis_jetzt / p0 - 1
    return "vermutlich eingepreist" if bewegung * ereignis["richtung"] >= schwelle else "nicht erkennbar"
