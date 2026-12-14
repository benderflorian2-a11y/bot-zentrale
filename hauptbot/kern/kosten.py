"""Zentrale Kostenverwaltung: jeder Datenanbieter weist aus, ob er kostet, welches Limit gilt, wie viel
schon verbraucht ist und wann der letzte erfolgreiche Abruf war.
Regeln: kostenpflichtig = gesperrt ohne ausdrueckliche Kostenfreigabe (Einstellung kosten_freigegeben).
Ist ein kostenloses Kontingent aufgebraucht, wird NICHT bezahlt, sondern der Abruf verweigert - der
Aufrufer nimmt eine kostenlose Alternative oder kennzeichnet die Analyse als nicht verfuegbar."""
import json, os, time, datetime as dt

# Angaben laut Anbieter-Seiten (Stand Dez. 2026, bei Aenderung hier anpassen). limit: (Anzahl, Sekunden)
ANBIETER = {
    "binance-public":  {"kostenpflichtig": False, "limits": [(1000, 60)], "kosten": "0", "schluessel": False},
    "fred":            {"kostenpflichtig": False, "limits": [(100, 60)], "kosten": "0", "schluessel": False},
    "ezb-wechselkurse": {"kostenpflichtig": False, "limits": [(30, 3600)], "kosten": "0", "schluessel": False},
    "alphavantage":    {"kostenpflichtig": False, "limits": [(5, 60), (25, 86400)], "kosten": "0 (Premium kostenpflichtig)", "schluessel": True},
    "finnhub":         {"kostenpflichtig": False, "limits": [(60, 60)], "kosten": "0 (Premium kostenpflichtig)", "schluessel": True},
    "sec-edgar":       {"kostenpflichtig": False, "limits": [(10, 1)], "kosten": "0", "schluessel": False},
    "rss":             {"kostenpflichtig": False, "limits": [(60, 60)], "kosten": "0", "schluessel": False},
    "messari":         {"kostenpflichtig": True, "limits": [(20, 60)], "kosten": "375 USD/Monat (Pro)", "schluessel": True},
    "finviz":          {"kostenpflichtig": True, "limits": [(10, 5)], "kosten": "39,50 USD/Monat (Elite)", "schluessel": True},
    "myfxbook":        {"kostenpflichtig": False, "limits": [(100, 86400)], "kosten": "0", "schluessel": True},
}

class Kostenverwaltung:
    def __init__(self, datei, freigaben=None, anbieter=None):
        """freigaben: {name: True} nur fuer AUSDRUECKLICH freigegebene kostenpflichtige Anbieter."""
        self.datei, self.freigaben = datei, dict(freigaben or {})
        self.anbieter = dict(anbieter or ANBIETER)
        self.d = {}
        if datei and os.path.exists(datei):
            with open(datei, encoding="utf-8") as f:
                self.d = json.load(f)

    def _speichern(self):
        if self.datei:
            tmp = self.datei + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.d, f)
            os.replace(tmp, self.datei)

    def _eintrag(self, name):
        return self.d.setdefault(name, {"zeiten": [], "gesamt": 0, "fehler": 0, "letzter_erfolg": None})

    def darf(self, name, t=None):
        """(True, '') oder (False, Grund). Bucht NICHTS."""
        a = self.anbieter.get(name)
        if a is None:
            return False, f"Anbieter {name} ist nicht registriert (unbekannte Kosten)"
        if a["kostenpflichtig"] and not self.freigaben.get(name):
            return False, f"{name} ist kostenpflichtig ({a['kosten']}) - keine Kostenfreigabe"
        t = time.time() if t is None else t
        zeiten = self._eintrag(name)["zeiten"]
        for n, fenster in a["limits"]:
            if sum(1 for x in zeiten if t - x < fenster) >= n:
                return False, f"{name}: Limit {n} Abrufe je {fenster} s erreicht"
        return True, ""

    def buchen(self, name, erfolg=True, t=None):
        t = time.time() if t is None else t
        e = self._eintrag(name)
        laengstes = max(f for _, f in self.anbieter[name]["limits"])
        e["zeiten"] = [x for x in e["zeiten"] if t - x < laengstes] + [t]
        e["gesamt"] += 1
        if erfolg:
            e["letzter_erfolg"] = dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat()
        else:
            e["fehler"] += 1
        self._speichern()

    def uebersicht(self, t=None):
        t = time.time() if t is None else t
        zeilen = []
        for name, a in sorted(self.anbieter.items()):
            e = self.d.get(name, {"zeiten": [], "gesamt": 0, "fehler": 0, "letzter_erfolg": None})
            rest = [f"{max(0, n - sum(1 for x in e['zeiten'] if t - x < f))}/{n} je {f}s" for n, f in a["limits"]]
            ok, grund = self.darf(name, t)
            zeilen.append({"anbieter": name, "kostenpflichtig": a["kostenpflichtig"], "kosten": a["kosten"],
                           "limit_rest": ", ".join(rest), "abrufe": e["gesamt"], "fehler": e["fehler"],
                           "letzter_erfolg": e["letzter_erfolg"], "status": "bereit" if ok else grund})
        return zeilen
