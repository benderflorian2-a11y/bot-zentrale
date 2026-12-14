"""Messari / Blockworks Data API (Messari gehoert seit Juni 2026 zu Blockworks).

Offiziell dokumentiert (docs.blockworks.com, Stand 10.12.2026):
  Basis-URL https://api.blockworks.com, Schluessel im Header X-Blockworks-API-Key,
  Antwort {"error": ..., "data": ...}, Pfade /query/tabular/<modell> und /query/timeseries/<modell>/<granularitaet>.
  Ratenlimits je Konto; bei Ueberschreitung HTTP 429.
NICHT geprueft (kein Schluessel vorhanden): genaue Modellnamen, Feldnamen, welche Modelle der Tarif freigibt.
Deshalb sind die Abfragen in den Einstellungen frei konfigurierbar und standardmaessig LEER.
Die alte Messari-API (api.messari.io) wird bewusst nicht verwendet.
"""
from .basis import Quelle, RatenLimit
from .datensatz import (Datensatz, aktualitaet_bewerten, qualitaet_bewerten, fehler_datensatz,
                        NICHT_KONFIGURIERT, FEHLER, OK)

BASIS = "https://api.blockworks.com"

class Messari(Quelle):
    name = "messari"
    kostenpflichtig = True          # API-Zugang laut Preisseite nur in bezahlten Tarifen (Pro: nur Assets-Endpunkte)
    schluessel_namen = ("api_key",)

    def __init__(self, einstellungen, ordner="."):
        super().__init__(einstellungen, ordner)
        self.limit = RatenLimit(self.e.get("max_anfragen_pro_minute", 10), 60)

    def _abrufen(self, symbol):
        abfragen = self.e.get("abfragen") or []
        if not abfragen:
            return [fehler_datensatz(self.name, symbol, "alle", NICHT_KONFIGURIERT,
                                     "keine Abfragen eingetragen (Modellnamen aus docs.blockworks.com uebernehmen)")]
        saetze = []
        for a in abfragen:
            params = {k: str(v).replace("{symbol}", symbol) for k, v in (a.get("parameter") or {}).items()}
            r, status, hinweis = self.get(BASIS + a["pfad"].replace("{symbol}", symbol), params=params,
                                          headers={"X-Blockworks-API-Key": self.schluessel("api_key") or ""})
            if r is None:
                saetze.append(fehler_datensatz(self.name, symbol, a["kategorie"], status, hinweis)); continue
            antwort = r.json()
            if antwort.get("error") or not antwort.get("data"):
                saetze.append(fehler_datensatz(self.name, symbol, a["kategorie"], FEHLER,
                                               f"Antwort ohne Daten: {antwort.get('error')}")); continue
            zeilen = antwort["data"] if isinstance(antwort["data"], list) else [antwort["data"]]
            saetze += self._zeilen(symbol, a, zeilen)
        return saetze

    def _zeilen(self, symbol, a, zeilen):
        zf, max_h = a.get("zeitfeld"), a.get("max_alter_stunden", self.e.get("max_alter_stunden", 26))
        if a["kategorie"] == "token_unlock":                 # ein Datensatz je kuenftigem Unlock
            out = []
            for z in zeilen:
                wert = {"datum": z.get(a["datumfeld"]), "anteil_angebot": z.get(a["anteilfeld"])}
                ok = wert["datum"] is not None and wert["anteil_angebot"] is not None
                out.append(Datensatz(self.name, symbol, "token_unlock", wert if ok else None, datenzeit=z.get(zf),
                                     aktualitaet=aktualitaet_bewerten(z.get(zf), max_h) if zf else "frisch",
                                     qualitaet="gut" if ok else "schlecht", abrufstatus=OK))
            return out
        z = max(zeilen, key=lambda x: str(x.get(zf, ""))) if zf else zeilen[0]
        wert, dz = z.get(a["wertfeld"]), z.get(zf) if zf else None
        akt = aktualitaet_bewerten(dz, max_h)
        return [Datensatz(self.name, symbol, a["kategorie"], wert, datenzeit=dz, aktualitaet=akt,
                          qualitaet=qualitaet_bewerten(wert, akt, OK), abrufstatus=OK)]
