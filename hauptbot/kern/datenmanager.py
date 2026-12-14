"""Zentraler Datenmanager: EIN Weg fuer alle Marktdaten aller Anbieter.

Jeder Abruf laeuft ueber abrufen():  Kostenpruefung -> Zwischenspeicher -> Wiederholungen -> Buchung.
Jeder Kurs-Datensatz traegt: Quelle, Zeitstempel (UTC), Datenalter, Zeitzone, Asset, Handelsplatz,
Verzoegerung und Qualitaetsstatus. Kerzenreihen werden bereinigt (Dubletten, leere Werte, unmoegliche
Kurse) und auf Luecken, Spruenge und Aktualitaet geprueft.

Regel fuer den Handel (kauf_erlaubt): neue Positionen nur mit Daten der Qualitaet GUT, nicht aelter als
erlaubt und nur dann verzoegert, wenn die Strategie das ausdruecklich zulaesst (Tagesstrategien).
Verzoegerte Daten werden NIE als Echtzeit ausgegeben (Feld verzoegert_min).
"""
from __future__ import annotations
import json, os, time, hashlib, datetime as dt
from dataclasses import dataclass, asdict, field
from . import kalender

GUT, FRAGLICH, SCHLECHT = "gut", "fraglich", "schlecht"

class QuelleGesperrt(Exception):
    """Abruf nicht erlaubt (Kosten, Limit, unbekannter Anbieter) - Analyse als nicht verfuegbar kennzeichnen."""

class AbrufFehler(Exception):
    """Abruf nach allen Wiederholungen fehlgeschlagen."""

def jetzt():
    return dt.datetime.now(dt.timezone.utc)

@dataclass
class Kurs:
    asset: str
    quelle: str
    handelsplatz: str
    zeitstempel: str              # UTC ISO - Zeitpunkt, fuer den der Anbieter den Preis angibt
    preis: float
    zeitzone: str = "UTC"         # Zeitzone des Handelsplatzes
    bid: float | None = None
    ask: float | None = None
    volumen: float | None = None
    verzoegert_min: int = 0       # 0 = Echtzeit laut Anbieter; >0 = bekannt verzoegert
    erfasst: str = field(default_factory=lambda: jetzt().isoformat())
    qualitaet: str = FRAGLICH
    hinweis: str = ""

    def alter_s(self, bezug=None):
        t = dt.datetime.fromisoformat(self.zeitstempel)
        return ((bezug or jetzt()) - t).total_seconds()

    def spread(self):
        if self.bid and self.ask and self.ask >= self.bid > 0:
            return (self.ask - self.bid) / ((self.ask + self.bid) / 2)
        return None

    def dict(self):
        return asdict(self)

def kurs_bewerten(k, max_alter_s, max_spread=0.005, bezug=None):
    """Setzt k.qualitaet und k.hinweis. Gibt k zurueck."""
    probleme = []
    if not k.preis or k.preis <= 0:
        probleme.append("Preis fehlt oder <= 0")
    if k.bid is not None and k.ask is not None and k.ask < k.bid:
        probleme.append("Ask unter Bid")
    alter = k.alter_s(bezug)
    if alter < -120:
        probleme.append(f"Zeitstempel {-alter:.0f} s in der Zukunft")
    elif alter > max_alter_s:
        probleme.append(f"veraltet ({alter / 60:.0f} min alt, erlaubt {max_alter_s / 60:.0f} min)")
    sp = k.spread()
    fraglich = []
    if sp is not None and sp > max_spread:
        fraglich.append(f"Spread {sp:.2%}")
    if k.verzoegert_min:
        fraglich.append(f"verzoegert {k.verzoegert_min} min")
    k.qualitaet = SCHLECHT if probleme else FRAGLICH if fraglich else GUT
    k.hinweis = "; ".join(probleme + fraglich)
    return k

def quellenvergleich(preise, toleranz=0.005):
    """preise: {quelle: preis}. (einig, max_abweichung). Eine Quelle allein = nicht bestaetigt."""
    werte = [p for p in preise.values() if p and p > 0]
    if len(werte) < 2:
        return False, None
    abw = max(werte) / min(werte) - 1
    return abw <= toleranz, abw

# ---------------------------------------------------------------- Kerzenreihen
def kerzen_bereinigen(kerzen):
    """kerzen: Liste dicts {t: 'YYYY-MM-DD' oder ISO, o,h,l,c,v (o/h/l/v optional)}.
    Entfernt Dubletten (gleiches t, letzter gewinnt), leere/unmoegliche Werte; sortiert.
    Rueckgabe: (bereinigt, probleme)."""
    probleme, nach_t = [], {}
    for k in kerzen:
        if k.get("t") in nach_t:
            probleme.append(f"Dublette {k['t']} entfernt")
        nach_t[k.get("t")] = k
    sauber = []
    for t in sorted(x for x in nach_t if x):
        k = nach_t[t]
        c = k.get("c")
        if c is None or c <= 0:
            probleme.append(f"{t}: Schlusskurs fehlt/ungueltig - entfernt")
            continue
        h, l, o = k.get("h"), k.get("l"), k.get("o")
        if h is not None and l is not None and (h < l or not (l - 1e-9 <= c <= h + 1e-9)
                                                or (o is not None and not (l - 1e-9 <= o <= h + 1e-9))):
            probleme.append(f"{t}: Hoch/Tief passen nicht zu Eroeffnung/Schluss - entfernt")
            continue
        sauber.append(k)
    return sauber, probleme

def kerzen_pruefen(kerzen, markt, heute=None, max_sprung=0.5, tageskerzen=True):
    """Prueft eine BEREINIGTE Tagesreihe. Rueckgabe: (qualitaet, probleme).
    - Luecken: fehlende Handelstage laut Boersenkalender (nur fuer Jahre mit Kalender pruefbar)
    - Spruenge > max_sprung von Schluss zu Schluss (Datenfehler oder nicht bereinigter Aktiensplit)
    - Aktualitaet: letzte Kerze muss vom letzten abgeschlossenen Handelstag sein"""
    probleme = []
    if len(kerzen) < 2:
        return SCHLECHT, ["zu wenig Kerzen"]
    tage = [dt.date.fromisoformat(k["t"][:10]) for k in kerzen]
    for a, b, ka, kb in zip(tage, tage[1:], kerzen, kerzen[1:]):
        if abs(kb["c"] / ka["c"] - 1) > max_sprung:
            probleme.append(f"Sprung {kb['c'] / ka['c'] - 1:+.0%} am {b} (Datenfehler oder Split?)")
        if tageskerzen:
            d = a + dt.timedelta(days=1)
            fehlend = 0
            while d < b:
                if d.year in kalender.MAERKTE.get(markt, {}).get("jahre", {d.year}) and kalender.handelstag(markt, d):
                    fehlend += 1
                d += dt.timedelta(days=1)
            if fehlend:
                probleme.append(f"{fehlend} Handelstag(e) fehlen zwischen {a} und {b}")
    if tageskerzen:
        heute = heute or jetzt().astimezone(kalender.zone(markt)).date()
        erwartet = heute - dt.timedelta(days=1)
        grenze = 0
        while not kalender.handelstag(markt, erwartet) and grenze < 10:
            erwartet -= dt.timedelta(days=1); grenze += 1
        if tage[-1] < erwartet:
            probleme.append(f"veraltet: letzte Kerze {tage[-1]}, erwartet {erwartet}")
    schwer = [p for p in probleme if p.startswith(("Sprung", "veraltet"))]
    return (SCHLECHT if schwer else FRAGLICH if probleme else GUT), probleme

# ---------------------------------------------------------------- Abruf mit Kosten, Cache, Wiederholung
class Datenmanager:
    def __init__(self, kosten, cache_ordner=None, http_get=None, warte=time.sleep):
        """http_get(url, params, timeout) -> Objekt mit status_code, text, content (z. B. requests.get)."""
        self.kosten, self.cache, self.warte = kosten, cache_ordner, warte
        if http_get is None:
            import requests
            http_get = lambda url, params=None, timeout=30: requests.get(url, params=params, timeout=timeout)
        self.http_get = http_get
        if cache_ordner:
            os.makedirs(cache_ordner, exist_ok=True)
        self.status = {}          # Anbieter -> {"ok": bool, "zeit": iso, "fehler": str}

    def _cache_pfad(self, anbieter, url, params):
        h = hashlib.sha256(json.dumps([anbieter, url, params], sort_keys=True).encode()).hexdigest()[:24]
        return os.path.join(self.cache, f"{anbieter}_{h}.json") if self.cache else None

    def abrufen(self, anbieter, url, params=None, ttl_s=0, art="json", versuche=3):
        pfad = self._cache_pfad(anbieter, url, params)
        if ttl_s and pfad and os.path.exists(pfad) and time.time() - os.path.getmtime(pfad) < ttl_s:
            with open(pfad, encoding="utf-8") as f:
                return json.load(f)["daten"]
        ok, grund = self.kosten.darf(anbieter)
        if not ok:
            self.status[anbieter] = {"ok": False, "zeit": jetzt().isoformat(), "fehler": grund}
            raise QuelleGesperrt(grund)
        letzter = None
        for v in range(versuche):
            try:
                r = self.http_get(url, params=params, timeout=30)
                self.kosten.buchen(anbieter, erfolg=r.status_code == 200)
                if r.status_code == 200:
                    daten = r.json() if art == "json" else r.text if art == "text" else r.content.hex()
                    if pfad and ttl_s:
                        with open(pfad, "w", encoding="utf-8") as f:
                            json.dump({"zeit": jetzt().isoformat(), "daten": daten}, f)
                    self.status[anbieter] = {"ok": True, "zeit": jetzt().isoformat(), "fehler": ""}
                    return daten
                letzter = f"HTTP {r.status_code}"
                if r.status_code in (400, 401, 403, 404, 451):        # Wiederholen hilft nicht
                    break
            except QuelleGesperrt:
                raise
            except Exception as x:
                letzter = str(x)[:200]
                self.kosten.buchen(anbieter, erfolg=False)
            if v < versuche - 1:
                ok, grund = self.kosten.darf(anbieter)
                if not ok:
                    letzter += f"; {grund}"
                    break
                self.warte(2 ** v)
        self.status[anbieter] = {"ok": False, "zeit": jetzt().isoformat(), "fehler": letzter}
        raise AbrufFehler(f"{anbieter}: {letzter}")

    def kauf_erlaubt(self, kurse, max_alter_s, verzoegerung_erlaubt_min=0):
        """Gate fuer neue Positionen. kurse: Liste bewerteter Kurs-Objekte (alle muessen passen).
        Rueckgabe: (erlaubt, gruende)."""
        gruende = []
        for k in kurse:
            if k.qualitaet == SCHLECHT:
                gruende.append(f"{k.asset} ({k.quelle}): Datenqualitaet schlecht - {k.hinweis}")
            if k.verzoegert_min > verzoegerung_erlaubt_min:
                gruende.append(f"{k.asset}: Daten {k.verzoegert_min} min verzoegert (erlaubt {verzoegerung_erlaubt_min})")
            if k.alter_s() > max_alter_s:
                gruende.append(f"{k.asset}: Kurs {k.alter_s() / 60:.0f} min alt")
        return not gruende, gruende
