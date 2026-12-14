"""Einheitliche Datenstruktur fuer alle externen Anbieter."""
from __future__ import annotations
import datetime as dt
from dataclasses import dataclass, asdict, field

FRISCH, VERALTET, UNBEKANNT = "frisch", "veraltet", "unbekannt"
GUT, FRAGLICH, SCHLECHT = "gut", "fraglich", "schlecht"
OK, FEHLER, RATENLIMIT, AUS, KEIN_SCHLUESSEL, NICHT_KONFIGURIERT, KOSTEN_GESPERRT = (
    "ok", "fehler", "ratenlimit", "deaktiviert", "kein_schluessel", "nicht_konfiguriert", "kosten_nicht_freigegeben")

def jetzt():
    return dt.datetime.now(dt.timezone.utc)

@dataclass
class Datensatz:
    quelle: str                      # z. B. "messari"
    symbol: str                      # z. B. "BTC", "AAPL", "EURUSD"
    kategorie: str                   # z. B. "marktkapitalisierung", "token_unlock", "sentiment"
    wert: object                     # Zahl, Text oder Dict
    erfasst: str = field(default_factory=lambda: jetzt().isoformat())   # wann WIR abgerufen haben
    datenzeit: str | None = None     # Zeitpunkt, fuer den der Anbieter den Wert angibt
    aktualitaet: str = UNBEKANNT
    qualitaet: str = FRAGLICH
    abrufstatus: str = OK
    hinweis: str = ""

    def dict(self):
        return asdict(self)

def aktualitaet_bewerten(datenzeit, max_alter_stunden, bezug=None):
    """frisch / veraltet / unbekannt (ohne Datenzeit kann Aktualitaet nicht belegt werden)."""
    if not datenzeit:
        return UNBEKANNT
    try:
        t = dt.datetime.fromisoformat(str(datenzeit).replace("Z", "+00:00"))
    except ValueError:
        return UNBEKANNT
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    alter = ((bezug or jetzt()) - t).total_seconds() / 3600
    return FRISCH if alter <= max_alter_stunden else VERALTET

def qualitaet_bewerten(wert, aktualitaet, abrufstatus):
    if abrufstatus != OK or wert is None or wert == "":
        return SCHLECHT
    if aktualitaet == VERALTET:
        return SCHLECHT
    if aktualitaet == UNBEKANNT:
        return FRAGLICH
    return GUT

def fehler_datensatz(quelle, symbol, kategorie, status, hinweis):
    return Datensatz(quelle, symbol, kategorie, None, abrufstatus=status, qualitaet=SCHLECHT, hinweis=hinweis)

def duplikate_entfernen(saetze):
    """Gleiche Quelle + Symbol + Kategorie + Datenzeit = Dublette; der zuletzt erfasste bleibt."""
    best = {}
    for s in saetze:
        k = (s.quelle, s.symbol, s.kategorie, s.datenzeit)
        if k not in best or s.erfasst >= best[k].erfasst:
            best[k] = s
    return list(best.values())

def konflikte(saetze, toleranz=0.02):
    """Gleiches Symbol + Kategorie aus VERSCHIEDENEN Quellen mit Zahlen, die mehr als toleranz abweichen."""
    gruppen, gefunden = {}, []
    for s in saetze:
        if isinstance(s.wert, (int, float)) and not isinstance(s.wert, bool) and s.abrufstatus == OK:
            gruppen.setdefault((s.symbol, s.kategorie), []).append(s)
    for (sym, kat), g in gruppen.items():
        quellen = {x.quelle for x in g}
        if len(quellen) < 2:
            continue
        lo, hi = min(x.wert for x in g), max(x.wert for x in g)
        if lo and abs(hi / lo - 1) > toleranz:
            gefunden.append({"symbol": sym, "kategorie": kat, "werte": {x.quelle: x.wert for x in g},
                             "abweichung": hi / lo - 1})
    return gefunden
