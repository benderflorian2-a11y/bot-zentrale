"""Einheitliche Boersen-Schnittstelle. Jede Boerse (Papier, Binance, spaeter weitere) muss genau diese
Funktionen anbieten - der Bot spricht nur ueber sie mit der Boerse. Fehlt eine Funktion, kann die Klasse
gar nicht erst erzeugt werden (Python-ABC), so faellt das sofort auf statt mitten im Handel.
Idee aus day-trader-skill (trader-broker: Orders nur ueber einen festen Weg), boersenunabhaengig gemacht.

Ergebnis von kaufen/verkaufen: dict mit status, menge, preis, wert_usdt, gebuehr_usdt, coin_netto, usdt_netto.
Neue Boerse anschliessen: Klasse von Boerse ableiten, alle Funktionen bauen, tests/test_schnittstelle.py
um die Klasse erweitern - erst dann im Bot verwenden (und erst nach Papier- und Testnetz-Pruefung)."""
from abc import ABC, abstractmethod

class Boerse(ABC):
    papier = True          # True = Spielgeld
    schritt = 0.00001      # kleinste Mengeneinheit des Paares

    @abstractmethod
    def auszahlung_erlaubt(self): """True, wenn der API-Schluessel Auszahlungen erlaubt (dann: Bot aus)."""
    @abstractmethod
    def bestand(self): """(usdt, coin) auf dem Konto."""
    @abstractmethod
    def offene_orders(self): """Liste offener Orders (dicts mit clientOrderId, type, origQty, stopPrice)."""
    @abstractmethod
    def order_status(self, cid): """Ergebnis-dict der Order mit dieser Kennung oder None."""
    @abstractmethod
    def heute_gehandelt(self): """True, wenn heute (UTC) schon eine Bot-Order ausgefuehrt wurde."""
    @abstractmethod
    def kaufen(self, usdt, p, cid=None): """Market-Kauf fuer usdt; p = erwarteter Preis."""
    @abstractmethod
    def verkaufen(self, menge, p, cid=None): """Market-Verkauf von menge Coins."""
    @abstractmethod
    def stop_setzen(self, menge, stoppreis, cid=None): """Stop-Market-Order; gibt die Kennung zurueck."""
    @abstractmethod
    def stops_loeschen(self): """Loescht alle Bot-Stops (nur Orders mit Kennung tb...)."""
