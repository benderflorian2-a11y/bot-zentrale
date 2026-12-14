"""Ausfuehrung: Papierkonto und echtes Binance-Konto mit GLEICHER Schnittstelle.

Jeder Auftrag liefert ein Ergebnis-Dict:
  status, menge (ausgefuehrt), preis (Durchschnitt), wert_usdt, gebuehr_usdt,
  coin_netto (Coin-Veraenderung nach Gebuehr), usdt_netto (USDT-Veraenderung nach Gebuehr)
Stop-Loss-Auftraege (Stop-Market) gibt es in beiden Konten, damit der Bot sie gleich behandelt.
Kostenmodell Papier: 0,10 % Gebuehr + 0,05 % Schlupf je Kauf und je Verkauf.
"""
from schnittstelle import Boerse
import json, os, time, hmac, hashlib, math, datetime as dt
from urllib.parse import urlencode
import requests
from marktdaten import hole, preis, DATEN_API, VerbindungsFehler

HANDEL = "https://api.binance.com"
TESTNETZ = "https://testnet.binance.vision"   # Binance Spot-Testnetz: echte Boersentechnik, Spielgeld
GEBUEHR, SCHLUPF = 0.001, 0.0005

def speichere_json(pfad, daten):
    tmp = pfad + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(daten, f, indent=2, ensure_ascii=False)
    os.replace(tmp, pfad)          # atomar: ein Absturz hinterlaesst nie eine halbe Datei

def utc_tag():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d")

def runden(wert, schritt):
    """Auf die Schrittweite der Boerse ABrunden (nie mehr verkaufen als vorhanden)."""
    stellen = max(0, -int(math.floor(math.log10(schritt))))
    return f"{math.floor(wert / schritt + 1e-9) * schritt:.{stellen}f}"

_ZAEHLER = iter(range(10**9))

def client_id(art):
    """Eindeutige Kennung je Auftrag: tb<UTC-Datum><B|S|P><Zeit><Zaehler><Zufall>. 'P' = Stop (Protection).
    Vorher nur Millisekunden: zwei Orders in derselben Millisekunde bekamen dieselbe Kennung (in den Tests
    gefunden, 10.12.2026). Jetzt Zaehler je Programmlauf + Zufall; Laenge <= 36 Zeichen (Binance-Grenze)."""
    import secrets
    return f"tb{utc_tag()}{art}{int(time.time() * 1000) % 10_000_000}{next(_ZAEHLER) % 1000:03d}{secrets.token_hex(2)}"

# --------------------------------------------------------------------------------------------
class PapierKonto(Boerse):
    papier = True
    schritt, tick = 0.00001, 0.01

    def __init__(self, pfad, start_usdt, coin):
        self.pfad, self.coin = pfad, coin
        if os.path.exists(pfad):
            with open(pfad, encoding="utf-8") as f:
                self.k = json.load(f)
        else:
            self.k = {"usdt": start_usdt, "coin": 0.0}
        self.k.setdefault("stops", [])
        self.k.setdefault("orders", {})
        self._speichern()

    def _speichern(self):
        speichere_json(self.pfad, self.k)

    def auszahlung_erlaubt(self):
        return False
    def bestand(self):
        return self.k["usdt"], self.k["coin"]
    def offene_orders(self):
        return list(self.k["stops"])
    def order_status(self, cid):
        return self.k["orders"].get(cid)
    def heute_gehandelt(self):
        tag = f"tb{utc_tag()}"
        return any(c.startswith(tag + "B") or c.startswith(tag + "S") for c in self.k["orders"])

    def _merken(self, cid, erg):
        self.k["orders"][cid] = erg
        self._speichern()
        return erg

    def kaufen(self, usdt, p, cid=None):
        ausf = p * (1 + SCHLUPF)
        menge = usdt / ausf
        self.k["usdt"] -= usdt
        self.k["coin"] += menge * (1 - GEBUEHR)
        return self._merken(cid or client_id("B"), {
            "status": "FILLED", "menge": menge, "preis": ausf, "wert_usdt": usdt,
            "gebuehr_usdt": usdt * GEBUEHR, "coin_netto": menge * (1 - GEBUEHR), "usdt_netto": -usdt})

    def verkaufen(self, menge, p, cid=None, schlupf=SCHLUPF):
        menge = min(menge, self.k["coin"])
        ausf = p * (1 - schlupf)
        wert = menge * ausf
        self.k["coin"] -= menge
        self.k["usdt"] += wert * (1 - GEBUEHR)
        return self._merken(cid or client_id("S"), {
            "status": "FILLED", "menge": menge, "preis": ausf, "wert_usdt": wert,
            "gebuehr_usdt": wert * GEBUEHR, "coin_netto": -menge, "usdt_netto": wert * (1 - GEBUEHR)})

    def stop_setzen(self, menge, stoppreis, cid=None):
        cid = cid or client_id("P")
        self.k["stops"].append({"clientOrderId": cid, "origQty": f"{menge:.8f}", "stopPrice": f"{stoppreis:.2f}",
                                "status": "NEW"})
        self._speichern()
        return cid
    def stops_loeschen(self):
        self.k["stops"] = []
        self._speichern()

    def stops_pruefen(self, tief, eroeffnung):
        """Spielt Stop-Market-Orders nach: ausgeloest, wenn das Tief den Stop erreicht.
        Ausfuehrung zum Stop-Kurs, bei Kurssprung darunter zum Eroeffnungskurs, plus doppelter Schlupf."""
        ausgefuehrt = []
        for s in list(self.k["stops"]):
            sp = float(s["stopPrice"])
            if tief <= sp:
                self.k["stops"].remove(s)
                erg = self.verkaufen(float(s["origQty"]), min(sp, eroeffnung), cid=s["clientOrderId"],
                                     schlupf=2 * SCHLUPF)
                ausgefuehrt.append((s["clientOrderId"], erg))
        self._speichern()
        return ausgefuehrt

# --------------------------------------------------------------------------------------------
class EchtKonto(Boerse):
    papier = False

    def __init__(self, symbol, key, secret, basis=HANDEL):
        self.symbol, self.coin, self.key, self.secret = symbol, symbol[:-4], key, secret
        self.basis = basis
        self.testnetz = basis == TESTNETZ
        f = {x["filterType"]: x for x in hole(f"{DATEN_API}/exchangeInfo", {"symbol": symbol})["symbols"][0]["filters"]}
        self.schritt = float(f["LOT_SIZE"]["stepSize"])
        self.tick = float(f["PRICE_FILTER"]["tickSize"])

    def _anfrage(self, methode, pfad, params):
        """Signierte Anfrage. Jeder Versuch wird NEU signiert (frischer Zeitstempel).
        Auftraege (POST) werden nie automatisch wiederholt - Gefahr doppelter Orders."""
        versuche = 1 if methode == "POST" else 3
        for versuch in range(versuche):
            p = dict(params, timestamp=int(time.time() * 1000), recvWindow=10000)
            q = urlencode(p)
            sig = hmac.new(self.secret.encode(), q.encode(), hashlib.sha256).hexdigest()
            try:
                r = requests.request(methode, f"{getattr(self, 'basis', HANDEL)}{pfad}?{q}&signature={sig}",
                                     headers={"X-MBX-APIKEY": self.key}, timeout=30)
                break
            except requests.RequestException as x:
                if versuch == versuche - 1:
                    raise VerbindungsFehler(f"Binance nicht erreichbar: {x}")
                time.sleep(10)
        if r.status_code != 200:
            raise RuntimeError(f"Binance-Fehler {r.status_code}: {r.text[:300]}")
        return r.json()

    def _auswerten(self, antwort):
        """Status, echte Menge, Durchschnittspreis, Gebuehren und Netto-Effekte aus der Binance-Antwort."""
        menge = float(antwort.get("executedQty", 0))
        wert = float(antwort.get("cummulativeQuoteQty", 0))
        geb_usdt = geb_coin = geb_quote = 0.0
        for f in antwort.get("fills", []):
            k = float(f["commission"])
            if f["commissionAsset"] == "USDT":
                geb_quote += k; geb_usdt += k
            elif f["commissionAsset"] == self.coin:
                geb_coin += k; geb_usdt += k * float(f["price"])
            else:                                             # z. B. BNB: wird ausserhalb des Bot-Kapitals bezahlt
                geb_usdt += k * preis(f["commissionAsset"] + "USDT")
        kauf = antwort.get("side") == "BUY"
        return {"status": antwort.get("status", "?"), "menge": menge,
                "preis": wert / menge if menge else 0.0, "wert_usdt": wert, "gebuehr_usdt": geb_usdt,
                "coin_netto": (menge - geb_coin) if kauf else -(menge + 0.0),
                "usdt_netto": -(wert + geb_quote) if kauf else (wert - geb_quote)}

    # --- Konto ---
    def auszahlung_erlaubt(self):
        return self._anfrage("GET", "/sapi/v1/account/apiRestrictions", {}).get("enableWithdrawals", True)
    def bestand(self):
        """GESAMTER Bestand auf dem Konto (frei + in Orders reserviert) - inkl. manueller Bestaende."""
        b = {x["asset"]: x for x in self._anfrage("GET", "/api/v3/account", {})["balances"]}
        u = b.get("USDT", {"free": 0, "locked": 0})
        c = b.get(self.coin, {"free": 0, "locked": 0})
        return float(u["free"]), float(c["free"]) + float(c["locked"])
    def offene_orders(self):
        return self._anfrage("GET", "/api/v3/openOrders", {"symbol": self.symbol})
    def heute_gehandelt(self):
        """Hat der Bot heute (UTC) schon einen Kauf/Verkauf an Binance geschickt? (Stops zaehlen nicht.)"""
        start = (int(time.time() * 1000) // 86_400_000) * 86_400_000
        tag = f"tb{utc_tag()}"
        return any(o["clientOrderId"].startswith((tag + "B", tag + "S")) for o in
                   self._anfrage("GET", "/api/v3/allOrders", {"symbol": self.symbol, "startTime": start}))
    def order_status(self, cid):
        """Status eines eigenen Auftrags (auch nach Verbindungsabbruch). None = gibt es nicht."""
        try:
            a = self._anfrage("GET", "/api/v3/order", {"symbol": self.symbol, "origClientOrderId": cid})
        except RuntimeError as x:
            if "-2013" in str(x):                             # Order does not exist
                return None
            raise
        a.setdefault("fills", [])
        if a.get("type") in ("STOP_LOSS", "STOP_LOSS_LIMIT") and float(a.get("executedQty", 0)) > 0:
            # Stop-Fill: Gebuehr steht nicht in der Antwort -> mit Standardsatz in USDT abschaetzen
            a["fills"] = [{"price": str(float(a["cummulativeQuoteQty"]) / float(a["executedQty"])),
                           "commission": str(float(a["cummulativeQuoteQty"]) * GEBUEHR), "commissionAsset": "USDT"}]
        erg = self._auswerten(a)
        erg["typ"] = a.get("type")
        return erg

    # --- Stop-Loss ---
    def stops_loeschen(self):
        for o in self.offene_orders():
            if o["clientOrderId"].startswith("tb") and o["type"] in ("STOP_LOSS", "STOP_LOSS_LIMIT"):
                self._anfrage("DELETE", "/api/v3/order", {"symbol": self.symbol, "orderId": o["orderId"]})
    def stop_setzen(self, menge, stoppreis, cid=None):
        """Stop-Market: wird bei Ausloesung als Market Order ausgefuehrt."""
        cid = cid or client_id("P")
        self._anfrage("POST", "/api/v3/order", {
            "symbol": self.symbol, "side": "SELL", "type": "STOP_LOSS",
            "quantity": runden(menge, self.schritt), "stopPrice": runden(stoppreis, self.tick),
            "newClientOrderId": cid})
        return cid

    # --- Auftraege ---
    def kaufen(self, usdt, p, cid=None):
        a = self._anfrage("POST", "/api/v3/order", {"symbol": self.symbol, "side": "BUY", "type": "MARKET",
                                                    "quoteOrderQty": f"{usdt:.2f}", "newOrderRespType": "FULL",
                                                    "newClientOrderId": cid or client_id("B")})
        a.setdefault("side", "BUY")
        return self._auswerten(a)
    def verkaufen(self, menge, p, cid=None):
        self.stops_loeschen()                                 # reservierte Coins freigeben
        a = self._anfrage("POST", "/api/v3/order", {"symbol": self.symbol, "side": "SELL", "type": "MARKET",
                                                    "quantity": runden(menge, self.schritt),
                                                    "newOrderRespType": "FULL",
                                                    "newClientOrderId": cid or client_id("S")})
        a.setdefault("side", "SELL")
        return self._auswerten(a)
