"""Signalverarbeitung mit externen Daten.

Grundregel: Externe Daten koennen einen KAUF nur VERHINDERN, nie ausloesen. Verkaeufe und Stops werden nie blockiert.
  - Aktive Quelle mit schlechter Datenqualitaet (Ausfall, veraltet, Ratenlimit) -> NO TRADE (kein Kauf).
  - Token-Unlock innerhalb der Frist ueber der Schwelle (Anteil am Angebot) -> NO TRADE.
  - Nachrichten-Risiko (Kategorie "risiko_meldung" mit bestaetigter Quelle) -> NO TRADE.
  - Widerspruechliche Zahlen aus verschiedenen Quellen (> 2 %) -> NO TRADE.
  - Sentiment wird nur protokolliert und beeinflusst die Entscheidung nicht.
Keine erfundenen Wahrscheinlichkeiten: es gibt nur Sperrgruende mit Quelle, keine Punktzahlen.
"""
import datetime as dt, json, os
from .datensatz import duplikate_entfernen, konflikte, SCHLECHT, AUS, OK
from .messari import Messari
from .finviz import Finviz
from .myfxbook import Myfxbook

QUELLEN = {"messari": Messari, "finviz": Finviz, "myfxbook": Myfxbook}

def quellen(einstellungen, ordner="."):
    cfg = (einstellungen or {}).get("externe_daten") or {}
    return [k(cfg.get(n, {}), ordner) for n, k in QUELLEN.items()]

def kauf_pruefen(einstellungen, symbol, ordner=".", protokoll=None, heute=None):
    """Rueckgabe: (kauf_erlaubt, gruende, datensaetze). Ohne aktive Quelle: (True, [], [])."""
    cfg = (einstellungen or {}).get("externe_daten") or {}
    regeln = cfg.get("regeln") or {}
    heute = heute or dt.datetime.now(dt.timezone.utc).date()
    aktive = [q for q in quellen(einstellungen, ordner) if q.e.get("aktiv")]
    if not aktive:
        return True, [], []
    saetze = []
    for q in aktive:
        saetze += q.abrufen(symbol)
    saetze = duplikate_entfernen(saetze)
    gruende = []
    for s in saetze:
        if s.abrufstatus != OK and s.abrufstatus != AUS:
            gruende.append(f"{s.quelle}: Daten nicht verfuegbar ({s.abrufstatus}: {s.hinweis})")
        elif s.qualitaet == SCHLECHT and s.kategorie != "sentiment":
            gruende.append(f"{s.quelle}: {s.kategorie} unbrauchbar ({s.aktualitaet})")
    frist = regeln.get("unlock_frist_tage", 14)
    schwelle = regeln.get("unlock_schwelle_prozent", 1.0)
    for s in saetze:
        if s.kategorie == "token_unlock" and s.wert:
            try:
                datum = dt.date.fromisoformat(str(s.wert["datum"])[:10])
                anteil = float(s.wert["anteil_angebot"])
            except (ValueError, TypeError, KeyError):
                gruende.append(f"{s.quelle}: Token-Unlock nicht auswertbar"); continue
            if 0 <= (datum - heute).days <= frist and anteil >= schwelle:
                gruende.append(f"{s.quelle}: Token-Unlock am {datum} ueber {anteil:.1f} % des Angebots")
        if s.kategorie == "risiko_meldung" and s.wert and s.qualitaet != SCHLECHT:
            gruende.append(f"{s.quelle}: Risiko-Meldung: {s.wert}")
    for k in konflikte(saetze, regeln.get("konflikt_toleranz", 0.02)):
        gruende.append(f"Widerspruch {k['symbol']} {k['kategorie']}: {k['werte']} ({k['abweichung']:.1%})")
    if protokoll:
        with open(protokoll, "a", encoding="utf-8") as f:
            for s in saetze:
                f.write(json.dumps(s.dict(), ensure_ascii=False, default=str) + "\n")
    return not gruende, gruende, saetze
