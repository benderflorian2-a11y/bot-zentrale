"""Broker-Schnittstelle v2 - fuer Krypto, Aktien und ETFs gleich.

Jeder Broker bekommt einen eigenen Adapter, der von Broker erbt. Strategien kennen keinen Broker.
Jeder Adapter meldet in FAEHIGKEITEN, was er wirklich kann. Eine Order mit nicht unterstuetztem Typ wird
NICHT umgebaut oder geraten, sondern mit Grund abgelehnt (Status ABGELEHNT) - der Aufrufer entscheidet.

Order-Lebenslauf: NEU -> (TEILWEISE) -> GEFUELLT | STORNIERT | ABGELEHNT | ABGELAUFEN
Jede Order hat eine eindeutige Kunden-Kennung (cid). Dieselbe cid zweimal = Dublette = abgelehnt.
Ausfuehrungen (Fills) werden einzeln mit Menge, Preis und Gebuehr gefuehrt -> Teilausfuehrungen sind
der Normalfall, nicht die Ausnahme.
"""
from __future__ import annotations
import datetime as dt
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict

MARKET, LIMIT, STOP, STOP_LIMIT = "MARKET", "LIMIT", "STOP", "STOP_LIMIT"
KAUF, VERKAUF = "BUY", "SELL"
NEU, TEILWEISE, GEFUELLT, STORNIERT, ABGELEHNT, ABGELAUFEN = (
    "NEU", "TEILWEISE", "GEFUELLT", "STORNIERT", "ABGELEHNT", "ABGELAUFEN")
OFFEN = (NEU, TEILWEISE)

@dataclass
class Fill:
    menge: float
    preis: float
    gebuehr: float            # in Asset-Waehrung
    zeit: str

@dataclass
class Order:
    cid: str
    symbol: str
    seite: str                # BUY | SELL
    typ: str                  # MARKET | LIMIT | STOP | STOP_LIMIT
    menge: float              # Stueck/Coins
    limit: float | None = None
    stop: float | None = None
    status: str = NEU
    fills: list = field(default_factory=list)
    grund: str = ""           # bei ABGELEHNT/STORNIERT
    erstellt: str = field(default_factory=lambda: dt.datetime.now(dt.timezone.utc).isoformat())
    besitzer: str = "bot"     # Bot-Orders tragen immer 'bot' - fremde Orders werden nie angefasst

    @property
    def gefuellt(self):
        return sum(f.menge for f in self.fills)
    @property
    def durchschnitt(self):
        m = self.gefuellt
        return sum(f.menge * f.preis for f in self.fills) / m if m else 0.0
    @property
    def gebuehren(self):
        return sum(f.gebuehr for f in self.fills)
    @property
    def rest(self):
        return max(0.0, self.menge - self.gefuellt)

    def dict(self):
        d = asdict(self)
        d.update(gefuellt=self.gefuellt, durchschnitt=self.durchschnitt, gebuehren=self.gebuehren)
        return d

    @classmethod
    def aus_dict(cls, d):
        d = {k: v for k, v in d.items() if k not in ("gefuellt", "durchschnitt", "gebuehren")}
        d["fills"] = [Fill(**f) for f in d.get("fills", [])]
        return cls(**d)

def pruefen(order, faehigkeiten):
    """Formale Pruefung vor dem Senden. Rueckgabe: None (ok) oder Ablehnungsgrund."""
    if order.seite not in (KAUF, VERKAUF):
        return f"unbekannte Seite {order.seite}"
    if order.typ not in faehigkeiten:
        return f"Ordertyp {order.typ} wird von diesem Broker nicht unterstuetzt (kann: {', '.join(sorted(faehigkeiten))})"
    if not order.menge or order.menge <= 0:
        return "Menge muss groesser als 0 sein"
    if order.typ in (LIMIT, STOP_LIMIT) and not (order.limit and order.limit > 0):
        return f"{order.typ} braucht einen Limitpreis"
    if order.typ in (STOP, STOP_LIMIT) and not (order.stop and order.stop > 0):
        return f"{order.typ} braucht einen Stoppreis"
    return None

class Broker(ABC):
    name = "basis"
    papier = True                      # False nur bei echten Adaptern - und die brauchen eine Freigabe
    FAEHIGKEITEN = frozenset()
    KLASSEN = frozenset()              # welche Anlageklassen dieser Broker handeln kann

    @abstractmethod
    def kontostand(self): """{waehrung: betrag} frei verfuegbar."""
    @abstractmethod
    def positionen(self): """{symbol: menge} (Bot UND fremd - Trennung macht das Bot-Buch)."""
    @abstractmethod
    def offene_orders(self): """Liste Order (nur offene)."""
    @abstractmethod
    def order_senden(self, order): """Gibt die Order mit aktuellem Status zurueck. Nie automatisch wiederholen."""
    @abstractmethod
    def order_status(self, cid): """Order oder None (unbekannt)."""
    @abstractmethod
    def order_stornieren(self, cid): """Order mit Status STORNIERT (oder unveraendert, wenn schon gefuellt)."""

    def order_aendern(self, cid, limit=None, stop=None, menge=None):
        """Standard: stornieren und neu senden (manche Broker koennen nicht aendern). Die neue Order bekommt
        die cid '<alt>-a<n>'. Ist die alte schon (teil)gefuellt, wird nur der Rest neu gestellt."""
        alt = self.order_status(cid)
        if alt is None or alt.status not in OFFEN:
            raise ValueError(f"Order {cid} ist nicht offen")
        alt = self.order_stornieren(cid)
        if alt.status != STORNIERT:
            return alt
        n = 1
        while self.order_status(f"{cid}-a{n}") is not None:
            n += 1
        neu = Order(f"{cid}-a{n}", alt.symbol, alt.seite, alt.typ, menge if menge is not None else alt.rest,
                    limit if limit is not None else alt.limit, stop if stop is not None else alt.stop)
        return self.order_senden(neu)

    def abgleich(self, erwartet_positionen, toleranz=1e-9):
        """Vergleicht Bot-Buch mit dem Broker. Rueckgabe: Liste Abweichungen (leer = passt)."""
        ist = self.positionen()
        probleme = []
        for sym, menge in erwartet_positionen.items():
            if ist.get(sym, 0.0) + toleranz < menge:
                probleme.append(f"{sym}: Bot-Buch {menge}, beim Broker nur {ist.get(sym, 0.0)}")
        return probleme
