"""Eine Meldung: Datenstruktur, Normalisierung, Relevanz, Richtung, Geruecht-Erkennung.
Bewertung ist regelbasiert und nachvollziehbar (Stichwortlisten) - KEINE Wahrscheinlichkeiten."""
from __future__ import annotations
import hashlib, re, datetime as dt
from dataclasses import dataclass, field, asdict

STUFE_NAME = {1: "Primaerquelle (Behoerde/Zentralbank/Boerse)", 2: "etabliertes Fachmedium", 3: "Aggregator/Social"}

KRYPTO = ("bitcoin", "btc", "crypto", "cryptocurrency", "binance", "stablecoin", "tether", "usdt",
          "spot bitcoin etf", "digital asset", "blockchain",
          "krypto", "kryptowaehrung", "kryptowaehrungen", "kryptoboerse", "bitcoins")
MAKRO = ("federal reserve", "fomc", "interest rate", "rate decision", "monetary policy", "inflation", "cpi",
         "consumer price", "payroll", "employment situation", "ecb", "european central bank", "rate hike", "rate cut",
         "ezb", "leitzins", "zinsentscheid", "notenbank", "zentralbank", "inflationsrate", "us notenbank")
NEG_HOCH = ("hack", "hacked", "hackers", "exploit", "exploited", "stolen", "drained", "insolvent", "insolvency",
            "bankrupt", "bankruptcy", "halts withdrawals", "suspends withdrawals", "withdrawals paused", "collapse",
            "collapses", "bans crypto", "criminal charges", "delist", "delisted", "delisting",
            "insolvenz", "pleite", "gehackt", "hackerangriff", "krypto verbot", "auszahlungen gestoppt")
NEG_MITTEL = ("lawsuit", "sues", "charged", "investigation", "probe", "crackdown", "outage", "penalty", "fined",
              "rate hike", "hawkish", "outflows", "sell-off", "selloff", "plunge", "liquidations",
              "klage", "ermittlungen", "razzia", "kurssturz", "zinserhoehung", "abfluesse", "boersencrash")
POS_HOCH = ("approves spot", "etf approved", "approval of spot", "legal tender")
POS_MITTEL = ("inflows", "adoption", "dovish", "rate cut", "record high", "buys bitcoin", "partnership",
              "zinssenkung", "rekordhoch", "zufluesse")
GERUECHT = ("reportedly", "rumor", "rumour", "sources say", "according to sources", "people familiar",
            "unconfirmed", "allegedly", "speculation", "could be", "considering",
            "angeblich", "geruechte", "geruechten zufolge", "insidern zufolge", "unbestaetigt", "spekulation")

def jetzt():
    return dt.datetime.now(dt.timezone.utc)

_UMLAUTE = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})

def normal(text):
    """Kleinbuchstaben, Umlaute ausgeschrieben (deutsche Quellen), nur a-z 0-9 und Leerzeichen."""
    return re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower().translate(_UMLAUTE)).strip()

def woerter(text):
    stopp = {"the", "a", "an", "of", "to", "in", "on", "for", "and", "as", "at", "by", "is", "with", "its", "after"}
    return {w for w in normal(text).split() if len(w) > 2 and w not in stopp}

def _enthaelt(text, liste):
    """Ganze Woerter/Phrasen: 'sues' trifft 'sues', aber nicht 'issues'."""
    return [w for w in liste if re.search(r"\b" + re.escape(w) + r"\b", text)]

@dataclass
class Meldung:
    quelle: str
    stufe: int                       # 1 Primaerquelle, 2 Fachmedium, 3 Aggregator
    titel: str
    url: str
    veroeffentlicht: str | None      # Veroeffentlichungszeit laut Quelle (UTC, ISO)
    ereignisdatum: str | None = None # tatsaechlicher Ereigniszeitpunkt, wenn bekannt (z. B. Termin)
    erfasst: str = field(default_factory=lambda: jetzt().isoformat())
    text: str = ""
    id: str = ""
    assets: list = field(default_factory=list)
    richtung: int | None = None      # +1 / -1 / None (unklar)
    staerke: str = "keine"           # keine / mittel / hoch
    treffer: list = field(default_factory=list)   # welche Stichwoerter die Bewertung begruenden
    geruecht: bool = False

    def __post_init__(self):
        if not self.id:
            self.id = hashlib.sha256((normal(self.titel) + "|" + (self.url or "")).encode()).hexdigest()[:16]
        t = normal(self.titel + " " + self.text)
        self.assets = (["BTC"] if _enthaelt(t, KRYPTO) else []) + (["MAKRO"] if _enthaelt(t, MAKRO) else [])
        nh, nm, ph, pm = (_enthaelt(t, l) for l in (NEG_HOCH, NEG_MITTEL, POS_HOCH, POS_MITTEL))
        neg, pos = (2 if nh else 1 if nm else 0), (2 if ph else 1 if pm else 0)
        if neg > pos:
            self.richtung, self.staerke = -1, "hoch" if neg == 2 else "mittel"
        elif pos > neg:
            self.richtung, self.staerke = 1, "hoch" if pos == 2 else "mittel"
        elif neg:                    # gleich stark positiv und negativ -> unklar
            self.richtung, self.staerke = None, "mittel"
        self.treffer = nh + nm + ph + pm
        self.geruecht = bool(_enthaelt(t, GERUECHT))

    def zeit(self):
        try:
            return dt.datetime.fromisoformat(self.veroeffentlicht)
        except (TypeError, ValueError):
            return None

    def dict(self):
        return asdict(self)
