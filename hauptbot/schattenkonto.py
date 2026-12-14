"""Gemeinsame Rechnung fuer alle Spielgeld-Schattenkonten (Arena-Bots, Nebenkonto).
Ein Konto handelt eine Strategie aus kern/strategiebibliothek auf mehreren Assets mit Tageskerzen:
  - Stop seit dem letzten Lauf (Tagestief; ohne Tief: Schluss) -> Verkauf zum Stop/Eroeffnung
  - Strategie-Signal auf allen geladenen Kerzen -> Einstieg / Ausstieg zum letzten Schluss
  - Groesse: Risiko je Trade bis Stop + 2 % Reserve, hoechstens max_anteil je Asset, nie mehr als freies Geld
  - Kosten je Seite in Prozent; jeder abgeschlossene Trade geht ins Fehlerbuch.
Sendet NIE Orders."""
import datetime as dt
from kern.backtest import Daten

def neu(start):
    return {"geld": float(start), "pos": {}, "tag": None, "trades": [], "start": float(start),
            "hoch": float(start), "max_minus": 0.0, "wert": float(start), "fehler": []}

LEIHKOSTEN_TAG = 0.0003      # Short: ca. 11 % pro Jahr fuer geliehene Coins (Schaetzung, schwankt je Boerse)

def posten(p):
    """Wert einer Position: Long = Menge x Kurs; Short = Sicherheit + Gewinn/Verlust."""
    if p.get("short"):
        return p["menge"] * (2 * p["einstieg"] - p["letzter"])
    return p["menge"] * p["letzter"]

def wert(k):
    return k["geld"] + sum(posten(p) for p in k["pos"].values())

def umkehren(kz):
    """Kehrwert-Kerzen: ein Long-Signal darauf ist ein Short-Signal auf das Original (Hoch/Tief getauscht)."""
    inv = lambda xs: [1 / x for x in xs] if xs else xs
    return {"t": kz["t"], "c": inv(kz["c"]), "o": inv(kz.get("o")), "h": inv(kz.get("l")), "l": inv(kz.get("h")),
            "v": kz.get("v")}

def signal(fabrik, kz, jahr, short=False):
    if short:
        drin, stop_inv = signal(fabrik, umkehren(kz), jahr)
        return drin, (1 / stop_inv if stop_inv else None)
    d = Daten(kz["t"], kz["c"], kz.get("o"), kz.get("h"), kz.get("l"), kz.get("v"), jahr)
    s = fabrik()
    s.vorbereiten(d)
    ziel, stop = 0.0, None
    for i in range(len(d)):
        ziel, stop = s.signal(i)
    return ziel > 0, stop

def schliessen(k, name, asset, preis, grund, tag, fb):
    p = k["pos"].pop(asset)
    p["letzter"] = preis
    k["geld"] += posten(p)
    ergebnis = (p["einstieg"] / preis - 1) if p.get("short") else (preis / p["einstieg"] - 1)
    t = {"tag": tag, "einstieg": p["einstieg"], "ausstieg": preis, "ergebnis": ergebnis, "short": bool(p.get("short")),
         "grund": grund, "tage": p.get("tage", 0), "anstieg_vorher": p.get("anstieg_vorher", 0.0)}
    k["trades"].append({"asset": asset, **t})
    if fb is not None:
        fb.eintragen(name, asset, t)

def tageslauf(k, name, kerzen, fabrik, risiko_prozent, max_anteil, kosten, heute, fb=None, jahr=365, short=False):
    """kerzen: {asset: {t,c,(o,h,l,v)}} abgeschlossene Tageskerzen, chronologisch.
    short=True: das Konto wettet auf fallende Kurse (Stop ueber dem Kurs, Leihkosten pro Tag)."""
    if k["tag"] == heute:
        return k
    k["fehler"] = []
    for asset, kz in kerzen.items():
        try:
            if not kz or len(kz["c"]) < 30:
                continue
            p = kz["c"][-1]
            pos = k["pos"].get(asset)
            if pos:
                for i, t in enumerate(kz["t"]):
                    if t <= pos["seit"]:
                        continue
                    pos["tage"] = pos.get("tage", 0) + 1
                    er = (kz.get("o") or kz["c"])[i]
                    if short:
                        k["geld"] -= pos["menge"] * pos["einstieg"] * LEIHKOSTEN_TAG
                        hoch = (kz.get("h") or kz["c"])[i]
                        if pos["stop"] and hoch >= pos["stop"]:
                            fill = (max(pos["stop"], er) if kz.get("h") else kz["c"][i]) * (1 + kosten)
                            schliessen(k, name, asset, fill, "Stop", t, fb)
                            pos = None
                            break
                        continue
                    tief = (kz.get("l") or kz["c"])[i]
                    if pos["stop"] and tief <= pos["stop"]:
                        fill = (min(pos["stop"], er) if kz.get("l") else kz["c"][i]) * (1 - kosten)
                        schliessen(k, name, asset, fill, "Stop", t, fb)
                        pos = None
                        break
                if pos:
                    pos["seit"] = kz["t"][-1]
            drin, stop = signal(fabrik, kz, jahr, short)
            if pos and not drin:
                schliessen(k, name, asset, p * (1 + kosten if short else 1 - kosten), "Signal weg", heute, fb)
            elif not pos and drin and stop and (stop > p if short else stop < p):
                w = wert(k)
                abstand = abs(stop - p) / p + 0.02
                groesse = min(w * risiko_prozent / 100 / abstand, w * max_anteil, k["geld"] / (1 + kosten))
                if groesse >= 10:
                    einstieg = p * (1 - kosten) if short else p * (1 + kosten)
                    ref = max(kz["c"][-20:]) if short else min(kz["c"][-20:])
                    k["pos"][asset] = {"menge": groesse / einstieg, "einstieg": einstieg, "stop": stop, "short": short,
                                       "seit": kz["t"][-1], "letzter": p, "tage": 0,
                                       "anstieg_vorher": (ref / p - 1) if short else (p / ref - 1)}
                    k["geld"] -= groesse
            if asset in k["pos"]:
                k["pos"][asset]["letzter"] = p
            if fb is not None:
                fb.nachbetrachten(asset, kz["t"], kz["c"])
        except Exception as x:
            k["fehler"].append(f"{asset}: {x}")
    k["wert"] = wert(k)
    k["hoch"] = max(k["hoch"], k["wert"])
    k["max_minus"] = min(k["max_minus"], k["wert"] / k["hoch"] - 1)
    k["tag"] = heute
    return k
