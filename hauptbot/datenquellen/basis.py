"""Gemeinsame Basis: Aktivierung, Kostenfreigabe, Schluessel aus dem Tresor, Ratenlimit, HTTP-Abruf."""
import os, time, json, collections
import requests
from .datensatz import fehler_datensatz, AUS, KEIN_SCHLUESSEL, KOSTEN_GESPERRT, FEHLER, RATENLIMIT

class RatenLimit:
    """Gleitendes Fenster: hoechstens n Anfragen in fenster_s Sekunden. Optional dauerhaft (Tageslimits)."""
    def __init__(self, n, fenster_s, datei=None):
        self.n, self.fenster, self.datei = n, fenster_s, datei
        self.zeiten = collections.deque(self._laden())
    def _laden(self):
        if self.datei and os.path.exists(self.datei):
            with open(self.datei) as f:
                return json.load(f)
        return []
    def _aufraeumen(self, t):
        while self.zeiten and t - self.zeiten[0] >= self.fenster:
            self.zeiten.popleft()
    def frei(self, t=None):
        t = time.time() if t is None else t
        self._aufraeumen(t)
        return len(self.zeiten) < self.n
    def buchen(self, t=None):
        self.zeiten.append(time.time() if t is None else t)
        if self.datei:
            with open(self.datei, "w") as f:
                json.dump(list(self.zeiten), f)

class Quelle:
    name = "basis"
    kostenpflichtig = False
    schluessel_namen = ()            # Namen im Windows-Tresor (Dienst "trendbot-<name>")

    def __init__(self, einstellungen, ordner="."):
        self.e = einstellungen or {}
        self.ordner = ordner
        self.limit = RatenLimit(10, 5)

    # --- Status ---
    def gesperrt_grund(self):
        """None = darf abrufen; sonst (Status, Hinweis)."""
        if not self.e.get("aktiv"):
            return AUS, "Quelle ist deaktiviert"
        if self.kostenpflichtig and not self.e.get("kosten_freigegeben"):
            return KOSTEN_GESPERRT, "kostenpflichtig - erst nach ausdruecklicher Kostenfreigabe nutzbar"
        if self.schluessel_namen and not all(self.schluessel(n) for n in self.schluessel_namen):
            return KEIN_SCHLUESSEL, "Zugangsdaten fehlen im Tresor (schluessel_einrichten.py)"
        return None

    def schluessel(self, name):
        """Zugangsdaten NIE aus Code oder Einstellungen - nur Tresor (keyring) oder Umgebungsvariable."""
        umgebung = os.environ.get(f"TRENDBOT_{self.name.upper()}_{name.upper()}")
        if umgebung:
            return umgebung
        try:
            import keyring
            return keyring.get_password(f"trendbot-{self.name}", name)
        except Exception:
            return None

    # --- HTTP ---
    def get(self, url, **kw):
        """Abruf mit Ratenlimit. Rueckgabe (antwort|None, status, hinweis)."""
        if not self.limit.frei():
            return None, RATENLIMIT, "eigenes Ratenlimit erreicht - Abruf uebersprungen"
        self.limit.buchen()
        try:
            r = requests.get(url, timeout=20, **kw)
        except requests.RequestException as x:
            return None, FEHLER, f"nicht erreichbar: {x}"
        if r.status_code == 429:
            return None, RATENLIMIT, f"Anbieter-Ratenlimit (Retry-After {r.headers.get('Retry-After', '?')} s)"
        if r.status_code != 200:
            return None, FEHLER, f"HTTP {r.status_code}"
        return r, "ok", ""

    def abrufen(self, symbol):
        """Liefert eine Liste von Datensaetzen. Nie eine Ausnahme nach aussen."""
        g = self.gesperrt_grund()
        if g:
            return [fehler_datensatz(self.name, symbol, "alle", g[0], g[1])]
        try:
            return self._abrufen(symbol)
        except Exception as x:
            return [fehler_datensatz(self.name, symbol, "alle", FEHLER, f"Verarbeitungsfehler: {x}")]

    def _abrufen(self, symbol):
        raise NotImplementedError
