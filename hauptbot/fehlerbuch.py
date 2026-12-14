"""Gedaechtnis: das Fehlerbuch. Jeder abgeschlossene Trade (Arena-Bots, Nebenkonto) wird mit Ursache und
Lehre gespeichert - nach festen, nachvollziehbaren Regeln (keine erfundene 'KI-Einsicht').
10 Tage nach dem Ausstieg schaut der Bot nach: War der Ausstieg zu frueh (Kurs danach deutlich hoeher)?
Lehren aendern NIE automatisch das Echtgeld-Verhalten; sie fliessen in die Arena (Nachfolger erben sie)
und in den Bericht."""
import json, os, datetime as dt

KATEGORIEN = {
    "gewinn": "Regel hat funktioniert - beibehalten",
    "zu_spaet": "Einstieg nach starkem Anstieg - nicht hinterherlaufen",
    "fehlausbruch": "Stop schnell getroffen (Fehlausbruch) - Bestaetigung abwarten",
    "trendwende": "Trend gedreht - Stop hat den Verlust begrenzt (kein Fehler)",
    "seitwaerts": "Verlust ueber Signal im Seitwaertsmarkt - Seitwaertsphasen meiden",
    "zu_frueh_raus": "Nach dem Ausstieg deutlich weiter gestiegen - Ausstieg war zu frueh",
    "liquidiert": "Hebel zu hoch fuer die Schwankung - Position liquidiert",
}

def einordnen(t):
    """t: dict mit ergebnis, grund ('Stop'|'Signal weg'), tage (Haltedauer), anstieg_vorher (Einstieg vs.
    20-Tage-Tief, Anteil). Rueckgabe: Kategorie."""
    if t["ergebnis"] > 0:
        return "gewinn"
    if t["grund"] == "Liquidation":
        return "liquidiert"
    if t.get("anstieg_vorher", 0) > 0.25:
        return "zu_spaet"
    if t["grund"] == "Stop":
        return "fehlausbruch" if t.get("tage", 99) <= 3 else "trendwende"
    return "seitwaerts"

class Fehlerbuch:
    def __init__(self, datei):
        self.datei = datei
        self.eintraege = []
        if datei and os.path.exists(datei):
            with open(datei, encoding="utf-8") as f:
                self.eintraege = [json.loads(z) for z in f if z.strip()]

    def speichern(self):
        if not self.datei:
            return
        tmp = self.datei + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for e in self.eintraege:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        os.replace(tmp, self.datei)

    def eintragen(self, konto, asset, t):
        e = {"konto": konto, "asset": asset, **t, "kategorie": einordnen(t), "nach10": None}
        e["lehre"] = KATEGORIEN[e["kategorie"]]
        self.eintraege.append(e)
        return e

    def nachbetrachten(self, asset, tage, schluss):
        """Fuer Trades dieses Assets, deren Ausstieg >= 10 Kerzen zurueckliegt: hoechster Schluss danach."""
        for e in self.eintraege:
            if e["asset"] != asset or e["nach10"] is not None or e["tag"] not in tage:
                continue
            i = tage.index(e["tag"])
            if len(tage) - 1 - i < 10:
                continue
            danach = schluss[i + 1:i + 11]          # Short: "weiter gelaufen" heisst weiter gefallen
            e["nach10"] = (e["ausstieg"] / min(danach) - 1) if e.get("short") else (max(danach) / e["ausstieg"] - 1)
            if e["nach10"] > 0.10 and e["kategorie"] in ("trendwende", "seitwaerts"):
                e["kategorie"], e["lehre"] = "zu_frueh_raus", KATEGORIEN["zu_frueh_raus"]

    def von(self, konten):
        return [e for e in self.eintraege if e["konto"] in konten]

    def lehren(self, konten=None, n=3):
        """Haeufigste Fehler-Kategorien (ohne Gewinne) als kurze Zeilen."""
        es = self.eintraege if konten is None else self.von(konten)
        z = {}
        for e in es:
            if e["kategorie"] != "gewinn":
                z[e["kategorie"]] = z.get(e["kategorie"], 0) + 1
        return [f"{n_}x {KATEGORIEN[k]}" for k, n_ in sorted(z.items(), key=lambda a: -a[1])[:n]]
