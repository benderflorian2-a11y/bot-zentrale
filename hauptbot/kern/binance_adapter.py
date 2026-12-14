"""Binance-Spot-Adapter fuer die Broker-Schnittstelle v2 (ein Adapter je Handelspaar).
Nutzt den bestehenden, getesteten EchtKonto-Code (Signatur, Wiederholungen, Auswertung der Fills).

Faehigkeiten: NUR MARKET und STOP (Stop-Market). Limit-Orders unterstuetzt die Binance-API zwar,
dieser Adapter aber (noch) nicht - sie werden mit Grund abgelehnt statt still umgebaut.
SICHERHEIT: Jede Order fragt vorher freigabe() - ohne gueltige Echtgeld-Freigabe wird NICHTS gesendet.
Echte Orders sind von dieser Arbeitsumgebung aus NICHT getestet (Binance antwortet hier mit HTTP 451);
getestet ist der Adapter gegen die simulierte Binance-API (tests/simulation.py).
"""
from __future__ import annotations
from .broker import Broker, Order, Fill, pruefen, MARKET, STOP, KAUF, VERKAUF, NEU, TEILWEISE, GEFUELLT, STORNIERT, ABGELEHNT

STATUS = {"NEW": NEU, "PARTIALLY_FILLED": TEILWEISE, "FILLED": GEFUELLT, "CANCELED": STORNIERT,
          "REJECTED": ABGELEHNT, "EXPIRED": ABGELEHNT}

class BinanceAdapter(Broker):
    name = "binance-spot"
    papier = False
    FAEHIGKEITEN = frozenset({MARKET, STOP})
    KLASSEN = frozenset({"krypto"})

    def __init__(self, konto, freigabe):
        """konto: konten.EchtKonto (ein Paar). freigabe(): (ok, gruende) - z. B. freigabe.pruefen."""
        self.k, self.freigabe = konto, freigabe
        self.orders = {}

    def kontostand(self):
        u, _ = self.k.bestand()
        return {"USDT": u}

    def positionen(self):
        _, c = self.k.bestand()
        return {self.k.symbol: c} if c > 0 else {}

    def offene_orders(self):
        out = []
        for o in self.k.offene_orders():
            typ = STOP if o.get("type", "").startswith("STOP") else o.get("type")
            out.append(Order(o["clientOrderId"], self.k.symbol, o.get("side", VERKAUF), typ, float(o["origQty"]),
                             stop=float(o.get("stopPrice") or 0) or None, status=STATUS.get(o.get("status"), NEU),
                             besitzer="bot" if str(o["clientOrderId"]).startswith("tb") else "fremd"))
        return out

    def order_senden(self, order):
        g = pruefen(order, self.FAEHIGKEITEN)
        if not g and order.symbol != self.k.symbol:
            g = f"Adapter ist fuer {self.k.symbol}, nicht {order.symbol}"
        if not g and (order.cid in self.orders or self.k.order_status(order.cid) is not None):
            g = "doppelte Kennung (cid) - Order wurde schon gesendet"
        if not g:
            ok, gruende = self.freigabe()
            if not ok:
                g = "Echtgeld nicht freigegeben: " + " | ".join(gruende)
        if g:
            order.status, order.grund = ABGELEHNT, g
            return order
        if order.typ == STOP:
            self.k.stop_setzen(order.menge, order.stop, cid=order.cid)
            order.status = NEU
        else:
            if order.seite == KAUF:
                # Binance-Market-Kauf in USDT: Menge x Referenzpreis (Limit oder Stop als Referenz noetig)
                ref = order.limit or order.stop
                if not ref:
                    order.status, order.grund = ABGELEHNT, "Market-Kauf braucht einen Referenzpreis (limit) fuer den USDT-Betrag"
                    return order
                erg = self.k.kaufen(order.menge * ref, ref, cid=order.cid)
            else:
                erg = self.k.verkaufen(order.menge, 0, cid=order.cid)
            self._fills(order, erg)
        self.orders[order.cid] = order
        return order

    def _fills(self, order, erg):
        if erg["menge"] > 0:
            order.fills = [Fill(erg["menge"], erg["preis"], erg["gebuehr_usdt"], order.erstellt)]
        order.status = STATUS.get(erg["status"], erg["status"])

    def order_status(self, cid):
        erg = self.k.order_status(cid)
        if erg is None:
            return None
        o = self.orders.get(cid) or Order(cid, self.k.symbol, "?", erg.get("typ") or "?", erg["menge"] or 0)
        self._fills(o, erg)
        return o

    def order_stornieren(self, cid):
        for o in self.k.offene_orders():
            if o["clientOrderId"] == cid:
                self.k._anfrage("DELETE", "/api/v3/order", {"symbol": self.k.symbol, "orderId": o["orderId"]})
                st = self.orders.get(cid) or Order(cid, self.k.symbol, o.get("side", VERKAUF), STOP, float(o["origQty"]))
                st.status = STORNIERT
                return st
        o = self.order_status(cid)
        if o is None:
            raise KeyError(f"Order {cid} unbekannt")
        return o
