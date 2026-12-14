"""Papier-Broker fuer Krypto, Aktien und ETFs: simulierte Ausfuehrung mit realistischen Kosten.

- Konten je Waehrung (EUR, USD, USDT), Positionen je Symbol, keine Leerverkaeufe, kein Hebel.
- Market-Orders nur bei geoeffnetem Markt (Boersenkalender); Limit/Stop bleiben liegen.
- Ausfuehrung zum Ask (Kauf) bzw. Bid (Verkauf) plus Schlupf; Stops bei Kurssprung zum Eroeffnungskurs.
- Teilausfuehrungen: hat ein Tick nur begrenzte Liquiditaet (Menge), wird nur diese ausgefuehrt.
- Geld bzw. Stuecke werden fuer offene Orders reserviert -> keine Ueberziehung, kein Doppelverkauf.
- Gebuehren: Asset.gebuehr_prozent je Ausfuehrung + Asset.gebuehr_fix einmal je Order.
- Zustand in einer JSON-Datei (atomar geschrieben) -> uebersteht Neustarts.
"""
from __future__ import annotations
import json, os, datetime as dt
from . import kalender
from .broker import (Broker, Order, Fill, pruefen, MARKET, LIMIT, STOP, STOP_LIMIT, KAUF, VERKAUF,
                     NEU, TEILWEISE, GEFUELLT, STORNIERT, ABGELEHNT, OFFEN)

def _jetzt():
    return dt.datetime.now(dt.timezone.utc)

class PapierBroker(Broker):
    name = "papier"
    papier = True
    FAEHIGKEITEN = frozenset({MARKET, LIMIT, STOP, STOP_LIMIT})
    KLASSEN = frozenset({"krypto", "aktie", "etf"})

    def __init__(self, assets, datei=None, start=None, uhr=_jetzt):
        """assets: {symbol: Asset}. start: {waehrung: betrag} nur beim ersten Anlegen."""
        self.assets, self.datei, self.uhr = assets, datei, uhr
        self.kurse = {}                        # symbol -> dict(bid, ask, hoch, tief, eroeffnung, liquiditaet)
        if datei and os.path.exists(datei):
            with open(datei, encoding="utf-8") as f:
                d = json.load(f)
            self.geld, self.bestand = d["geld"], d["bestand"]
            self.orders = {c: Order.aus_dict(o) for c, o in d["orders"].items()}
        else:
            self.geld, self.bestand, self.orders = dict(start or {}), {}, {}
            self._speichern()

    # ---------------------------------------------------------------- Zustand
    def _speichern(self):
        if not self.datei:
            return
        tmp = self.datei + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"geld": self.geld, "bestand": self.bestand,
                       "orders": {c: o.dict() for c, o in self.orders.items()}}, f)
        os.replace(tmp, self.datei)

    def _reserviert_geld(self, waehrung, ohne=None):
        r = 0.0
        for o in self.orders.values():
            if o.status in OFFEN and o.seite == KAUF and o.cid != ohne and self.assets[o.symbol].waehrung == waehrung:
                a = self.assets[o.symbol]
                p = o.limit or o.stop or self._preis(o.symbol, KAUF) or 0
                r += a.kosten(o.rest * p) + o.rest * p
        return r

    def _reserviert_stueck(self, symbol, ohne=None):
        return sum(o.rest for o in self.orders.values()
                   if o.status in OFFEN and o.seite == VERKAUF and o.symbol == symbol and o.cid != ohne)

    def _preis(self, symbol, seite):
        k = self.kurse.get(symbol)
        if not k:
            return None
        return k["ask"] if seite == KAUF else k["bid"]

    # ---------------------------------------------------------------- Schnittstelle
    def kontostand(self):
        return {w: b - self._reserviert_geld(w) for w, b in self.geld.items()}

    def positionen(self):
        return {s: m for s, m in self.bestand.items() if m > 0}

    def offene_orders(self):
        return [o for o in self.orders.values() if o.status in OFFEN]

    def order_status(self, cid):
        return self.orders.get(cid)

    def order_senden(self, order):
        if order.cid in self.orders:
            dub = Order(order.cid, order.symbol, order.seite, order.typ, order.menge, order.limit, order.stop,
                        status=ABGELEHNT, grund="doppelte Kennung (cid) - Order wurde schon gesendet")
            return dub
        grund = self._ablehnungsgrund(order)
        if grund:
            order.status, order.grund = ABGELEHNT, grund
            self.orders[order.cid] = order
            self._speichern()
            return order
        self.orders[order.cid] = order
        if order.typ == MARKET:
            self._ausfuehren(order, self._preis(order.symbol, order.seite), schlupf_faktor=1)
        else:
            self._liegende_pruefen(order.symbol)
        self._speichern()
        return order

    def order_stornieren(self, cid):
        o = self.orders.get(cid)
        if o is None:
            raise KeyError(f"Order {cid} unbekannt")
        if o.status in OFFEN:
            o.status, o.grund = STORNIERT, "storniert"
            self._speichern()
        return o

    # ---------------------------------------------------------------- Kurse und Ausfuehrung
    def markt(self, symbol, bid, ask, hoch=None, tief=None, eroeffnung=None, liquiditaet=None):
        """Neuer Kurs (aus dem Datenmanager oder dem Backtest). Prueft liegende Orders."""
        self.kurse[symbol] = {"bid": bid, "ask": ask, "hoch": hoch if hoch is not None else ask,
                              "tief": tief if tief is not None else bid,
                              "eroeffnung": eroeffnung, "liquiditaet": liquiditaet}
        self._liegende_pruefen(symbol)
        self._speichern()

    def _ablehnungsgrund(self, o):
        g = pruefen(o, self.FAEHIGKEITEN)
        if g:
            return g
        a = self.assets.get(o.symbol)
        if a is None:
            return f"unbekanntes Symbol {o.symbol}"
        if a.klasse not in self.KLASSEN:
            return f"Anlageklasse {a.klasse} wird nicht unterstuetzt"
        if abs(o.menge / a.schritt - round(o.menge / a.schritt)) > 1e-6:
            return f"Menge {o.menge} passt nicht zur Schrittweite {a.schritt}"
        offen, grund, _ = kalender.status(a.markt, self.uhr())
        if o.typ == MARKET and not offen:
            return f"Markt {a.markt} geschlossen: {grund}"
        p = o.limit or o.stop or self._preis(o.symbol, o.seite)
        if p is None:
            return "kein aktueller Kurs - Order nicht moeglich"
        if o.menge * p < a.min_order:
            return f"Orderwert {o.menge * p:.2f} {a.waehrung} unter Mindestorder {a.min_order}"
        if o.seite == KAUF:
            frei = self.geld.get(a.waehrung, 0.0) - self._reserviert_geld(a.waehrung)
            noetig = o.menge * p + a.kosten(o.menge * p)
            if noetig > frei + 1e-9:
                return f"zu wenig {a.waehrung}: noetig {noetig:.2f}, frei {frei:.2f} (kein Hebel)"
        else:
            frei = self.bestand.get(o.symbol, 0.0) - self._reserviert_stueck(o.symbol)
            if o.menge > frei + 1e-12:
                return f"Verkauf {o.menge} groesser als freier Bestand {frei} (keine Leerverkaeufe)"
        return None

    def _ausfuehren(self, o, preis, schlupf_faktor=1):
        a, k = self.assets[o.symbol], self.kurse.get(o.symbol, {})
        if preis is None:
            return
        menge = o.rest
        if k.get("liquiditaet") is not None:
            menge = min(menge, k["liquiditaet"])
            menge = int(menge / a.schritt + 1e-9) * a.schritt
            if menge <= 0:
                return
        s = a.schlupf_prozent / 100 * schlupf_faktor
        p = preis * (1 + s) if o.seite == KAUF else preis * (1 - s)
        if o.typ in (LIMIT, STOP_LIMIT) and o.limit:
            p = min(p, o.limit) if o.seite == KAUF else max(p, o.limit)
        wert = menge * p
        gebuehr = wert * a.gebuehr_prozent / 100 + (a.gebuehr_fix if not o.fills else 0.0)
        w = a.waehrung
        if o.seite == KAUF:
            self.geld[w] = self.geld.get(w, 0.0) - wert - gebuehr
            self.bestand[o.symbol] = self.bestand.get(o.symbol, 0.0) + menge
        else:
            self.geld[w] = self.geld.get(w, 0.0) + wert - gebuehr
            self.bestand[o.symbol] = self.bestand.get(o.symbol, 0.0) - menge
        o.fills.append(Fill(menge, p, gebuehr, self.uhr().isoformat()))
        o.status = GEFUELLT if o.rest <= a.schritt * 1e-6 else TEILWEISE

    def _liegende_pruefen(self, symbol):
        k = self.kurse.get(symbol)
        if not k:
            return
        a = self.assets.get(symbol)
        if a and not kalender.offen(a.markt, self.uhr()):
            return                                       # ausserhalb der Handelszeit wird nichts ausgefuehrt
        for o in list(self.orders.values()):
            if o.symbol != symbol or o.status not in OFFEN:
                continue
            if o.typ == MARKET:
                self._ausfuehren(o, self._preis(symbol, o.seite))
            elif o.typ == LIMIT:
                if o.seite == KAUF and k["tief"] <= o.limit:
                    self._ausfuehren(o, min(o.limit, k["ask"]), schlupf_faktor=0)
                elif o.seite == VERKAUF and k["hoch"] >= o.limit:
                    self._ausfuehren(o, max(o.limit, k["bid"]), schlupf_faktor=0)
            elif o.typ in (STOP, STOP_LIMIT):
                ausgeloest = k["tief"] <= o.stop if o.seite == VERKAUF else k["hoch"] >= o.stop
                if not ausgeloest:
                    continue
                if o.typ == STOP_LIMIT:
                    o.typ = LIMIT                       # ausgeloest: wird zur Limit-Order
                    self._liegende_pruefen(symbol)
                    continue
                er = k.get("eroeffnung")
                if o.seite == VERKAUF:
                    fill = min(o.stop, er) if er is not None else min(o.stop, k["bid"])
                else:
                    fill = max(o.stop, er) if er is not None else max(o.stop, k["ask"])
                self._ausfuehren(o, fill, schlupf_faktor=2)
