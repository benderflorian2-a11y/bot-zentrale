"""Asset-Stammdaten: jede handelbare Sache hat Klasse, Markt, Waehrung, Mindestorder und Kostenmodell.
Strategien und Risikomanager bekommen IMMER ein Asset-Objekt - so kann ein Signal einer Klasse nicht
unbemerkt auf eine andere uebertragen werden (Asset.klasse wird ueberall mitgeprueft)."""
from dataclasses import dataclass, asdict

KLASSEN = ("krypto", "aktie", "etf")

@dataclass(frozen=True)
class Asset:
    symbol: str                 # BTCUSDT, AAPL, QQQ, SAP.DE
    klasse: str                 # krypto | aktie | etf
    markt: str                  # KRYPTO | US | XETRA (kern.kalender)
    waehrung: str               # USDT | USD | EUR
    min_order: float = 10.0     # kleinster Orderwert in Asset-Waehrung
    schritt: float = 1.0        # kleinste Mengeneinheit (Aktien: 1 Stueck, Krypto z. B. 0.00001)
    gebuehr_prozent: float = 0.10   # je Seite in %
    gebuehr_fix: float = 0.0        # je Order, in Asset-Waehrung (z. B. 1 EUR bei vielen Brokern)
    schlupf_prozent: float = 0.05   # angenommener Schlupf je Seite in %
    name: str = ""

    def __post_init__(self):
        if self.klasse not in KLASSEN:
            raise ValueError(f"unbekannte Anlageklasse {self.klasse}")

    def kosten(self, wert):
        """Erwartete Kosten einer Order (Gebuehr + Schlupf) in Asset-Waehrung."""
        return wert * (self.gebuehr_prozent + self.schlupf_prozent) / 100 + self.gebuehr_fix

    def dict(self):
        return asdict(self)

STANDARD_UNIVERSUM = [
    Asset("BTCUSDT", "krypto", "KRYPTO", "USDT", 5.0, 0.00001, 0.10, 0.0, 0.05, "Bitcoin"),
    Asset("ETHUSDT", "krypto", "KRYPTO", "USDT", 5.0, 0.0001, 0.10, 0.0, 0.05, "Ethereum"),
    # ETFs/Aktien: Kostenmodell vorsichtig (1 EUR bzw. 1 USD fix + 0,05 % Schlupf), bis ein Broker feststeht
    Asset("QQQ", "etf", "US", "USD", 1.0, 1.0, 0.0, 1.0, 0.05, "Invesco QQQ (NASDAQ-100)"),
    Asset("SPY", "etf", "US", "USD", 1.0, 1.0, 0.0, 1.0, 0.05, "SPDR S&P 500"),
    Asset("EUNL.DE", "etf", "XETRA", "EUR", 1.0, 1.0, 0.0, 1.0, 0.05, "iShares Core MSCI World"),
    Asset("AAPL", "aktie", "US", "USD", 1.0, 1.0, 0.0, 1.0, 0.05, "Apple"),
    Asset("SAP.DE", "aktie", "XETRA", "EUR", 1.0, 1.0, 0.0, 1.0, 0.05, "SAP"),
]

def universum(eintraege=None):
    """Aus Einstellungen (Liste von dicts) oder Standard. Doppelte Symbole sind ein Fehler."""
    liste = [Asset(**e) for e in eintraege] if eintraege else list(STANDARD_UNIVERSUM)
    symbole = [a.symbol for a in liste]
    if len(set(symbole)) != len(symbole):
        raise ValueError("doppelte Symbole im Universum")
    return {a.symbol: a for a in liste}
