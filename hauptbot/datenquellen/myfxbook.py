"""Myfxbook API - OPTIONAL, standardmaessig AUS (der Bot hat kein Forex-Modul).

Offiziell (myfxbook.com/api, v1.38): https://www.myfxbook.com/api/<methode>.json
  login (email, password) -> Sitzung; Sitzung ist an die Login-IP gebunden und laeuft nach 1 Monat ab;
  get-community-outlook: kostenlos 100 Abrufe je 24 h; zu viele Logins -> "Max login attempts reached".
  Nutzungsbedingung: damit gebaute Software muss kostenlos sein.
Zugangsdaten nur im Tresor; Passwort wird nie protokolliert. Sitzung wird gespeichert und wiederverwendet,
um unnoetige Logins zu vermeiden; bei "Invalid session" genau EIN neuer Login.
Community-Sentiment ist nur ein Zusatzsignal und loest nie einen Trade aus.
"""
import os, json, datetime as dt
from .basis import Quelle, RatenLimit
from .datensatz import Datensatz, fehler_datensatz, jetzt, AUS, FEHLER, OK, FRISCH

BASIS = "https://www.myfxbook.com/api"
FOREX_MODUL_VORHANDEN = False
SITZUNG_TAGE = 30

class Myfxbook(Quelle):
    name = "myfxbook"
    schluessel_namen = ("email", "passwort")

    def __init__(self, einstellungen, ordner="."):
        super().__init__(einstellungen, ordner)
        self.sitzung_datei = os.path.join(ordner, "myfxbook_sitzung.json")
        self.limit = RatenLimit(self.e.get("max_abrufe_pro_tag", 100), 86400,
                                datei=os.path.join(ordner, "myfxbook_abrufe.json"))

    def gesperrt_grund(self):
        if not FOREX_MODUL_VORHANDEN and not self.e.get("ohne_forex_modul_testen"):
            return AUS, "kein Forex-Modul vorhanden - Myfxbook bleibt deaktiviert"
        return super().gesperrt_grund()

    def _sitzung(self, neu=False):
        if not neu and os.path.exists(self.sitzung_datei):
            with open(self.sitzung_datei) as f:
                s = json.load(f)
            if jetzt() - dt.datetime.fromisoformat(s["seit"]) < dt.timedelta(days=SITZUNG_TAGE - 1):
                return s["sitzung"]
        r, status, hinweis = self.get(f"{BASIS}/login.json", params={"email": self.schluessel("email"),
                                                                      "password": self.schluessel("passwort")})
        if r is None:
            raise RuntimeError(f"Login fehlgeschlagen: {hinweis}")
        a = r.json()
        if a.get("error"):
            raise RuntimeError(f"Login abgelehnt: {a.get('message')}")      # keine Wiederholungsschleife
        with open(self.sitzung_datei, "w") as f:
            json.dump({"sitzung": a["session"], "seit": jetzt().isoformat()}, f)
        return a["session"]

    def _abrufen(self, symbol):
        for versuch in range(2):
            r, status, hinweis = self.get(f"{BASIS}/get-community-outlook.json",
                                          params={"session": self._sitzung(neu=versuch == 1)})
            if r is None:
                return [fehler_datensatz(self.name, symbol, "sentiment", status, hinweis)]
            a = r.json()
            if a.get("error") and "session" in str(a.get("message", "")).lower() and versuch == 0:
                continue                                                     # einmal neu einloggen
            if a.get("error"):
                return [fehler_datensatz(self.name, symbol, "sentiment", FEHLER, a.get("message", ""))]
            for s in a.get("symbols", []):
                if s.get("name") == symbol:
                    wert = {"long_prozent": s.get("longPercentage"), "short_prozent": s.get("shortPercentage")}
                    return [Datensatz(self.name, symbol, "sentiment", wert, aktualitaet=FRISCH, qualitaet="gut",
                                      abrufstatus=OK, hinweis="Community-Sentiment, nur Zusatzsignal")]
            return [fehler_datensatz(self.name, symbol, "sentiment", FEHLER, "Symbol nicht im Outlook")]
        return [fehler_datensatz(self.name, symbol, "sentiment", FEHLER, "Sitzung ungueltig")]
