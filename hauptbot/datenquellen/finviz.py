"""Finviz Elite - Export/API fuer Aktien und ETFs (nur mit Finviz-Elite-Abo).

Offiziell (finviz.com, Stand 10.12.2026): Export/API ist Teil von Elite (39,50 USD/Monat oder 299,50 USD/Jahr),
Token unter "API and Exports" im Konto, Limit 10 Anfragen je 5 Sekunden ueber alle Export-Endpunkte,
bei Ueberschreitung HTTP 429 mit Retry-After 5. Elite liefert Echtzeitkurse und Pre-/Aftermarket.
Die Export-Adresse ist einstellbar; Standard ist die in Finviz-Beispielen genutzte elite.finviz.com/export.ashx
(vor Aktivierung im eigenen Konto unter "API and Exports" pruefen). Kein Scraping, keine Browser-Automatisierung.
Finviz-CSV enthaelt keinen Datenzeitstempel -> Aktualitaet "unbekannt" -> Qualitaet hoechstens "fraglich".
Dieses Modul hat im Bot derzeit KEINEN Abnehmer, weil es noch kein Aktien-/ETF-Modul gibt.
"""
import csv, io
from .basis import Quelle, RatenLimit
from .datensatz import Datensatz, fehler_datensatz, qualitaet_bewerten, UNBEKANNT, FEHLER, OK

class Finviz(Quelle):
    name = "finviz"
    kostenpflichtig = True
    schluessel_namen = ("auth_token",)

    def __init__(self, einstellungen, ordner="."):
        super().__init__(einstellungen, ordner)
        self.limit = RatenLimit(10, 5)

    def _abrufen(self, symbol):
        url = self.e.get("export_url", "https://elite.finviz.com/export.ashx")
        params = dict(self.e.get("screener_parameter") or {"v": "152", "t": symbol})
        params["auth"] = self.schluessel("auth_token")
        r, status, hinweis = self.get(url, params=params)
        if r is None:
            return [fehler_datensatz(self.name, symbol, "screener", status, hinweis)]
        zeilen = list(csv.DictReader(io.StringIO(r.text)))
        if not zeilen or "Ticker" not in zeilen[0]:
            return [fehler_datensatz(self.name, symbol, "screener", FEHLER, "Export ohne erwartete Spalte 'Ticker'")]
        spalten = self.e.get("spalten") or {"Price": "kurs", "Change": "tagesaenderung", "Volume": "volumen",
                                            "Relative Volume": "relatives_volumen", "Perf Month": "performance_monat"}
        out = []
        for z in zeilen:
            for spalte, kategorie in spalten.items():
                roh = (z.get(spalte) or "").replace("%", "").replace(",", "").strip()
                try:
                    wert = float(roh)
                except ValueError:
                    wert = None
                out.append(Datensatz(self.name, z["Ticker"], kategorie, wert, datenzeit=None, aktualitaet=UNBEKANNT,
                                     qualitaet=qualitaet_bewerten(wert, UNBEKANNT, OK), abrufstatus=OK,
                                     hinweis="Finviz liefert keinen Datenzeitstempel"))
        return out
