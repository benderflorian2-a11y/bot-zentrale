"""Budget-Uebersicht: Wo steht das Bot-Kapital, wie viel Risiko ist noch erlaubt?  (nur Anzeige)
Idee aus day-trader-skill (trader-budget), angepasst an das Bot-Buch (manuelle Bestaende zaehlen nie mit).
Aufruf:  python trend_bot.py budget"""
import risiko, buchhaltung

def uebersicht(e, st, p, stoppreis, trades, wert_vortag):
    buch = st["buch"]
    wert = buchhaltung.wert(buch, p)
    gebunden = buch["coin"] * p
    gebuehren = sum(float(t["gebuehr_usdt"]) for t in trades)
    offen = risiko.offenes_risiko(gebunden, p, stoppreis, e["gap_reserve_prozent"])
    max_offen = wert * e["max_offenes_risiko_prozent"] / 100
    tv = risiko.tagesverlust(wert_vortag, wert)
    dd = risiko.drawdown(st.get("hoch"), wert)
    return {"zugewiesen": buch["start"], "wert": wert, "gewinn": wert - buch["start"], "gebunden": gebunden,
            "frei": buch["usdt"], "gebuehren": gebuehren, "offenes_risiko": offen, "max_offenes_risiko": max_offen,
            "risiko_je_trade": wert * e["risiko_pro_trade_prozent"] / 100,
            "tagesverlust": tv, "tagesverlust_rest": max(0.0, e["tagesverlust_limit_prozent"] / 100 - tv) * (wert_vortag or wert),
            "drawdown": dd, "notbremse_abstand": max(0.0, e["notbremse_prozent"] / 100 - dd) * (st.get("hoch") or wert),
            "stoppreis": stoppreis, "trades": len(trades)}

def text(b, coin):
    return "\n".join([
        f"BUDGET (nur Bot-Kapital - manuelle Bestaende zaehlen nicht mit)",
        f"  Zugewiesen {b['zugewiesen']:.2f} USDT | jetzt {b['wert']:.2f} USDT ({b['gewinn']:+.2f} USDT nach Gebuehren)",
        f"  Gebunden in {coin}: {b['gebunden']:.2f} USDT | frei: {b['frei']:.2f} USDT",
        f"  Gebuehren gesamt: {b['gebuehren']:.2f} USDT in {b['trades']} Trades",
        f"  Offenes Risiko bis Stop" + (f" ({b['stoppreis']:,.2f})" if b['stoppreis'] else "") + f": "
        f"{b['offenes_risiko']:.2f} von max. {b['max_offenes_risiko']:.2f} USDT",
        f"  Risiko je neuem Trade: max. {b['risiko_je_trade']:.2f} USDT",
        f"  Heute noch erlaubter Verlust bis Kaufsperre: {b['tagesverlust_rest']:.2f} USDT",
        f"  Abstand zur Notbremse: {b['notbremse_abstand']:.2f} USDT (aktuell {b['drawdown']:.2%} unter Hoechststand)"])
