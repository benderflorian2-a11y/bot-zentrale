"""Bestandsabgrenzung: Der Bot fuehrt ein eigenes Buch ueber SEIN Kapital.

- Beim ersten Lauf bekommt der Bot hoechstens 'zugewiesenes_kapital_usdt' an USDT und 0 Coins.
  Coins, die schon auf dem Konto liegen, gelten als manueller Bestand und werden nie gehandelt.
- Jede Ausfuehrung (Kauf, Verkauf, Stop) wird mit den ECHTEN Mengen aus der Boersenantwort gebucht.
- Abgleich mit der Boerse: fehlen Coins oder USDT, die laut Buch dem Bot gehoeren, oder liegen
  fremde offene Orders auf dem Paar, meldet der Abgleich ein Problem -> der Bot sperrt neue Orders.
"""
import datetime as dt

def neu(kapital, usdt_auf_konto, coin_auf_konto, papier):
    usdt = kapital if papier else min(kapital, usdt_auf_konto)
    return {"usdt": usdt, "coin": 0.0, "einstieg": None, "start": usdt, "hoch": usdt,
            "manuell_coin_bei_start": 0.0 if papier else coin_auf_konto,
            "seit": dt.datetime.now(dt.timezone.utc).date().isoformat()}

def buchen(buch, erg):
    """Bucht eine Ausfuehrung. Durchschnittlicher Einstiegskurs wird bei Kaeufen mitgefuehrt."""
    vorher = buch["coin"]
    buch["usdt"] += erg["usdt_netto"]
    buch["coin"] = max(0.0, buch["coin"] + erg["coin_netto"])
    if erg["coin_netto"] > 0 and erg["preis"]:
        alt = buch["einstieg"] or erg["preis"]
        buch["einstieg"] = (alt * vorher + erg["preis"] * erg["coin_netto"]) / (vorher + erg["coin_netto"])
    if buch["coin"] * (erg["preis"] or 1) < 1e-6:
        buch["einstieg"] = None

def wert(buch, preis):
    return buch["usdt"] + buch["coin"] * preis

def abgleich(buch, usdt_auf_konto, coin_auf_konto, schritt, offene_orders):
    """Vergleicht das Buch mit dem echten Konto. Rueckgabe: Liste von Problemen (leer = alles stimmt)."""
    probleme = []
    if coin_auf_konto + 2 * schritt < buch["coin"]:
        probleme.append(f"Auf dem Konto liegen {coin_auf_konto:.8f} Coins, laut Bot-Buch gehoeren dem Bot "
                        f"{buch['coin']:.8f}. Wurde von Hand verkauft?")
    if usdt_auf_konto + 0.01 < buch["usdt"] * 0.999:
        probleme.append(f"Auf dem Konto sind {usdt_auf_konto:.2f} USDT frei, laut Bot-Buch gehoeren dem Bot "
                        f"{buch['usdt']:.2f}. Wurde Geld abgezogen oder anders verwendet?")
    fremde = [o for o in offene_orders if not str(o.get("clientOrderId", "")).startswith("tb")]
    if fremde:
        probleme.append(f"{len(fremde)} fremde offene Order(s) auf diesem Paar (nicht vom Bot).")
    return probleme
