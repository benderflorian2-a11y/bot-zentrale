"""Market Analyst: Kursdaten holen und pruefen, Orderbuch/Spread/Liquiditaet pruefen."""
import time, datetime as dt
import requests

DATEN_API = "https://data-api.binance.vision/api/v3"
TAG_MS = 86_400_000

class DatenFehler(Exception): pass
class VerbindungsFehler(Exception): pass

def hole(url, params=None, versuche=3):
    """GET mit Wiederholung bei Verbindungsproblemen (10 s, 20 s Pause)."""
    fehler = ""
    for i in range(versuche):
        try:
            r = requests.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
            fehler = f"HTTP {r.status_code}: {r.text[:200]}"
        except requests.RequestException as x:
            fehler = str(x)
        if i < versuche - 1:
            time.sleep(10 * (i + 1))
    raise VerbindungsFehler(f"Keine Verbindung zu {url} ({fehler})")

def preis(symbol):
    return float(hole(f"{DATEN_API}/ticker/price", {"symbol": symbol})["price"])

def kursdaten(symbol, anzahl=205):
    """Tageskerzen bis gestern + aktueller Preis. Bei Zweifel an der Datenqualitaet -> DatenFehler."""
    k = hole(f"{DATEN_API}/klines", {"symbol": symbol, "interval": "1d", "limit": anzahl})[:-1]
    if len(k) < 201:
        raise DatenFehler(f"Nur {len(k)} Tageskerzen erhalten, mind. 201 noetig.")
    for a, b in zip(k, k[1:]):
        if b[0] - a[0] != TAG_MS:
            raise DatenFehler(f"Luecke in den Kursdaten nach dem {dt.datetime.fromtimestamp(a[0] / 1000, dt.timezone.utc):%d.%m.%Y}.")
    gestern = (int(time.time() * 1000) // TAG_MS - 1) * TAG_MS
    if k[-1][0] != gestern:
        raise DatenFehler("Kursdaten sind veraltet (letzte Tageskerze ist nicht von gestern).")
    schluss = [float(x[4]) for x in k]
    if min(schluss) <= 0 or any(abs(b / a - 1) > 0.5 for a, b in zip(schluss, schluss[1:])):
        raise DatenFehler("Unplausibler Kurssprung (ueber 50 % an einem Tag) in den Daten.")
    p = preis(symbol)
    # Grosser Sprung seit gestern: KEIN Datenfehler mehr (sonst koennte der Bot im Crash nicht verkaufen).
    # Der Bot blockiert dann nur neue Kaeufe; Verkaeufe und Stops bleiben erlaubt.
    auffaellig = abs(p / schluss[-1] - 1) > 0.2
    return {"schluss": schluss, "tief_gestern": float(k[-1][3]), "eroeffnung_gestern": float(k[-1][1]),
            "preis": p, "preis_auffaellig": auffaellig, "volumen": [float(x[7]) for x in k]}

def spread(symbol):
    """Aktueller Spread (Anteil, 0.001 = 0,1 %) - nur fuer Alarme."""
    b = hole(f"{DATEN_API}/ticker/bookTicker", {"symbol": symbol})
    bid, ask = float(b["bidPrice"]), float(b["askPrice"])
    return (ask - bid) / ((ask + bid) / 2)

def markt_handelbar(symbol, betrag_usdt, seite, max_spread=0.001, min_tiefe_faktor=5):
    """Prueft Spread und Liquiditaet im Orderbuch vor einem Auftrag.
    Rueckgabe: (True/False, Begruendung)."""
    b = hole(f"{DATEN_API}/depth", {"symbol": symbol, "limit": 100})
    if not b["bids"] or not b["asks"]:
        return False, "Orderbuch leer"
    bid, ask = float(b["bids"][0][0]), float(b["asks"][0][0])
    mitte = (bid + ask) / 2
    spread = (ask - bid) / mitte
    if spread > max_spread:
        return False, f"Spread zu gross ({spread:.3%})"
    buch = b["asks"] if seite == "BUY" else b["bids"]
    tiefe = sum(float(p) * float(q) for p, q in buch if abs(float(p) / mitte - 1) <= 0.005)
    if tiefe < betrag_usdt * min_tiefe_faktor:
        return False, f"Zu wenig Liquiditaet ({tiefe:,.0f} USDT innerhalb 0,5 %)"
    return True, f"Spread {spread:.3%}, Liquiditaet {tiefe:,.0f} USDT"
