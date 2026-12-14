"""Waehrungsumrechnung in die Basiswaehrung EURO mit den offiziellen EZB-Referenzkursen (kostenlos).
Quelle: https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip (ein Kurs je Arbeitstag, ~16 Uhr MEZ).
Annahme (offen dokumentiert): USDT wird wie USD behandelt. Weicht USDT spuerbar von 1 USD ab
(Entkopplung), ist das ein eigenes Risiko - der Datenmanager vergleicht dafuer USDT gegen USDC.
Fuer Datum ohne EZB-Kurs (Wochenende/Feiertag) gilt der letzte Kurs davor; aelter als 5 Tage = veraltet."""
import csv, io, os, zipfile, datetime as dt

URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
ALIAS = {"USDT": "USD", "USDC": "USD"}
MAX_ALTER_TAGE = 5

class Wechselkurse:
    def __init__(self, kurse):
        """kurse: {datum(date): {waehrung: einheiten_je_euro}}"""
        self.kurse = kurse
        self.tage = sorted(kurse)

    @classmethod
    def aus_csv(cls, text):
        kurse = {}
        for z in csv.DictReader(io.StringIO(text)):
            d = dt.date.fromisoformat(z["Date"].strip())
            kurse[d] = {k.strip(): float(v) for k, v in z.items() if k and k.strip() not in ("Date", "")
                        and v and v.strip() not in ("N/A", "")}
        return cls(kurse)

    @classmethod
    def laden(cls, pfad):
        with open(pfad, encoding="utf-8") as f:
            return cls.aus_csv(f.read())

    @classmethod
    def herunterladen(cls, hole_bytes, speichern=None):
        """hole_bytes(url) -> bytes (Abruf ueber den Datenmanager, damit Limits/Kosten gezaehlt werden)."""
        z = zipfile.ZipFile(io.BytesIO(hole_bytes(URL)))
        text = z.read(z.namelist()[0]).decode("utf-8")
        if speichern:
            with open(speichern, "w", encoding="utf-8") as f:
                f.write(text)
        return cls.aus_csv(text)

    def kurs(self, waehrung, datum=None):
        """(Einheiten je Euro, Kursdatum, veraltet?)"""
        w = ALIAS.get(waehrung, waehrung)
        if w == "EUR":
            return 1.0, datum, False
        datum = datum or dt.date.today()
        import bisect
        i = bisect.bisect_right(self.tage, datum) - 1
        while i >= 0 and w not in self.kurse[self.tage[i]]:
            i -= 1
        if i < 0:
            raise KeyError(f"kein EZB-Kurs fuer {waehrung} bis {datum}")
        tag = self.tage[i]
        return self.kurse[tag][w], tag, (datum - tag).days > MAX_ALTER_TAGE

    def in_euro(self, betrag, waehrung, datum=None):
        k, tag, alt = self.kurs(waehrung, datum)
        return betrag / k, tag, alt

    def aus_euro(self, betrag_eur, waehrung, datum=None):
        k, tag, alt = self.kurs(waehrung, datum)
        return betrag_eur * k, tag, alt
