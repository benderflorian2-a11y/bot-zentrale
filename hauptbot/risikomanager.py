"""Zentraler Risikomanager - hat bei JEDEM Kauf das letzte Wort.

Alle Kaufsperren stehen hier an einer Stelle (vorher verteilt im Handelslauf). Kein anderes Modul
(Strategie, Scanner, Nachrichten, externe Daten) kann diese Pruefung umgehen oder Grenzen aendern:
andere Module koennen hier nur ZUSAETZLICHE Sperren melden, nie eine Sperre aufheben.

Idee aus day-trader-skill (trader-risk/check.py), angepasst an Krypto-Spot mit Tageskerzen:
  - Stop muss vorhanden sein und unter dem Kaufkurs liegen
  - Hoechstverlust je Trade (inkl. Gap-Reserve) darf das Risikobudget nicht ueberschreiten
  - Cash-Puffer, maximale Positionsgroesse, maximale Kaeufe pro Tag
  - Fingerabdruck: gesendet wird nur exakt die Order, die geprueft wurde
VERKAEUFE werden nie gesperrt - raus muss immer moeglich sein.
"""
import hashlib, json

def _f(x):
    return float(x or 0)

def interne_sperren(k, e):
    """k: Kontext des geplanten Kaufs (siehe trend_bot.handel). Liefert ALLE zutreffenden Sperrgruende."""
    g = []
    betrag, p, sp, wert = _f(k["betrag"]), _f(k["preis"]), k.get("stoppreis"), _f(k["wert"])
    gap = e["gap_reserve_prozent"] / 100
    if betrag < k["min_order"]:
        g.append(f"Kauf waere kleiner als {k['min_order']} USDT (Kapital oder Risikobudget zu klein)")
    if k.get("schutz_fehlt"):
        g.append("Stop-Schutz fehlt (kritischer Fehler offen)")
    if k.get("preis_auffaellig"):
        g.append("Preis weicht ueber 20 % vom gestrigen Schluss ab")
    if not sp or sp <= 0 or sp >= p:
        g.append("kein gueltiger Stop-Loss unter dem Kaufkurs")
    elif betrag > 0 and k.get("neue_position", True):
        # Hoechstverlust je Trade: gilt fuer die NEUE Position ab Einstieg. Nachkaeufe in eine laufende
        # Position begrenzt die Regel 'offenes Risiko' (Summe aller moeglichen Verluste bis zum Stop).
        verlust = betrag * ((p - sp) / p + gap)
        budget = wert * e["risiko_pro_trade_prozent"] / 100
        if verlust > budget * 1.001 + 0.01:
            g.append(f"moeglicher Verlust {verlust:.2f} USDT ueber Risikobudget je Trade {budget:.2f} USDT")
    if _f(k["tagesverlust"]) >= e["tagesverlust_limit_prozent"] / 100:
        g.append(f"Tagesverlust {_f(k['tagesverlust']):.2%} ueber Limit")
    if _f(k["risiko_nach"]) > wert * e["max_offenes_risiko_prozent"] / 100:
        g.append(f"offenes Risiko {_f(k['risiko_nach']):.2f} USDT waere ueber dem Limit")
    puffer = wert * e["cash_puffer_prozent"] / 100
    if _f(k["buch_usdt"]) - betrag < puffer - 0.01:
        g.append(f"Cash-Puffer: nach dem Kauf blieben weniger als {puffer:.2f} USDT frei")
    if _f(k["ist_wert"]) + betrag > wert * e["max_position_prozent"] / 100 + 0.01:
        g.append(f"Position waere groesser als {e['max_position_prozent']} % des Bot-Kapitals")
    if k.get("kaeufe_heute", 0) >= e["max_kaeufe_pro_tag"]:
        g.append(f"schon {k['kaeufe_heute']} Kauf/Kaeufe heute (Grenze {e['max_kaeufe_pro_tag']})")
    if k.get("heute_gehandelt"):
        g.append("heute wurde schon gehandelt (Schutz vor doppelten Orders)")
    return g

def kauf_pruefen(k, e, weitere=()):
    """Interne Regeln zuerst; nur wenn alles frei ist, laufen die weiteren Pruefungen (Boerse, Orderbuch,
    externe Daten, Nachrichten) - in fester Reihenfolge, die erste Sperre gewinnt.
    weitere: Liste von Funktionen ohne Argumente -> None (frei) oder Sperrgrund (Text).
    Ein Fehler in einer Pruefung SPERRT den Kauf (im Zweifel sicher).
    Rueckgabe: (erlaubt, gruende)."""
    gruende = interne_sperren(k, e)
    if gruende:
        return False, gruende
    for pruefung in weitere:
        try:
            g = pruefung()
        except Exception as x:
            g = f"Pruefung fehlgeschlagen ({getattr(pruefung, '__name__', 'unbekannt')}): {x}"
        if g:
            return False, [g]
    return True, []

# ---------- Fingerabdruck: nur exakt die gepruefte Order darf raus ----------
def fingerabdruck(seite, symbol, betrag=None, menge=None):
    d = {"seite": seite, "symbol": symbol,
         "betrag": None if betrag is None else round(float(betrag), 6),
         "menge": None if menge is None else round(float(menge), 10)}
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]

def freigeben(st, seite, symbol, betrag=None, menge=None):
    st["order_freigabe"] = fingerabdruck(seite, symbol, betrag, menge)

def freigabe_pruefen(st, seite, symbol, betrag=None, menge=None):
    """Kaeufe brauchen eine passende Freigabe des Risikomanagers (wird beim Pruefen verbraucht).
    Verkaeufe brauchen keine - raus muss immer moeglich sein."""
    if seite != "BUY":
        return True
    ok = st.pop("order_freigabe", None) == fingerabdruck(seite, symbol, betrag, menge)
    return ok

# =====================================================================================================
# PORTFOLIO-PRUEFUNG (ab Programmstand 8) - gleiche oberste Instanz, jetzt ueber ALLE Anlageklassen.
# Alle Betraege in EURO (Basiswaehrung). Grenzen gelten fuer das GESAMTE Bot-Kapital, nicht je Klasse.
# =====================================================================================================
PORTFOLIO_STANDARD = {
    "risiko_pro_trade_prozent": 0.25,     # moeglicher Verlust bis Stop inkl. Gap-Reserve und Kosten
    "tagesverlust_limit_prozent": 0.75,
    "gesamtverlust_limit_prozent": 10.0,  # vom Startkapital: darunter keine neuen Kaeufe mehr (manuelle Pruefung)
    "max_offenes_risiko_prozent": 1.5,
    "max_position_prozent": 25.0,         # eine Position hoechstens 25 % des Kapitals
    "cash_puffer_prozent": 10.0,
    "max_positionen": 6,
    "max_klasse_prozent": 60.0,           # Konzentration: hoechstens 60 % in einer Anlageklasse
    "korrelation_grenze": 0.8,            # ab hier gelten zwei Assets als 'gleiches Risiko'
    "max_risiko_korreliert_prozent": 0.5, # Summe Risiko einer korrelierten Gruppe
    "max_kaeufe_pro_tag": 3,
    "max_kaeufe_pro_woche": 10,
    "gap_reserve_prozent": 2.0,
}

def portfolio_pruefen(antrag, p, e=None):
    """antrag: {symbol, klasse, wert_eur, preis, stop, kosten_eur, fingerabdruck}
    p (Portfolio, alles EUR): {kapital, start, wert_vortag, frei, positionen: [{symbol, klasse, wert_eur,
       risiko_eur, einstieg, preis}], kaeufe_heute, kaeufe_woche, fingerabdruecke_heute: set,
       korrelation: {(a, b): r}, kritischer_fehler: str|None}
    Rueckgabe: (erlaubt, gruende) - ALLE zutreffenden Gruende. Verkaeufe werden hier nie geprueft."""
    e = {**PORTFOLIO_STANDARD, **(e or {})}
    g, kap = [], float(p["kapital"])
    w, preis, stop = float(antrag["wert_eur"]), float(antrag["preis"]), antrag.get("stop")
    gap = e["gap_reserve_prozent"] / 100
    pos = p.get("positionen", [])
    if p.get("kritischer_fehler"):
        g.append(f"kritischer Fehler offen: {p['kritischer_fehler']}")
    if not stop or stop <= 0 or stop >= preis:
        g.append("kein gueltiger Stop-Loss unter dem Kaufkurs")
        risiko = w
    else:
        risiko = w * ((preis - stop) / preis + gap) + float(antrag.get("kosten_eur", 0))
    if risiko > kap * e["risiko_pro_trade_prozent"] / 100 * 1.001 + 0.01:
        g.append(f"Risiko {risiko:.2f} EUR ueber {e['risiko_pro_trade_prozent']} % je Trade")
    if p.get("wert_vortag") and kap < p["wert_vortag"] * (1 - e["tagesverlust_limit_prozent"] / 100):
        g.append("Tagesverlustlimit erreicht")
    if kap < p["start"] * (1 - e["gesamtverlust_limit_prozent"] / 100):
        g.append(f"Gesamtverlustlimit erreicht ({kap / p['start'] - 1:+.1%} seit Start)")
    offen = sum(x["risiko_eur"] for x in pos)
    if offen + risiko > kap * e["max_offenes_risiko_prozent"] / 100 + 0.01:
        g.append(f"offenes Risiko waere {offen + risiko:.2f} EUR (max. {kap * e['max_offenes_risiko_prozent'] / 100:.2f})")
    gleich = [x for x in pos if x["symbol"] == antrag["symbol"]]
    if w + sum(x["wert_eur"] for x in gleich) > kap * e["max_position_prozent"] / 100 + 0.01:
        g.append(f"Position waere groesser als {e['max_position_prozent']} % des Kapitals")
    if float(p["frei"]) - w - float(antrag.get("kosten_eur", 0)) < kap * e["cash_puffer_prozent"] / 100 - 0.01:
        g.append("Cash-Puffer wuerde unterschritten (kein Hebel)")
    if not gleich and len(pos) >= e["max_positionen"]:
        g.append(f"schon {len(pos)} Positionen (max. {e['max_positionen']})")
    klasse_wert = sum(x["wert_eur"] for x in pos if x["klasse"] == antrag["klasse"]) + w
    if klasse_wert > kap * e["max_klasse_prozent"] / 100 + 0.01:
        g.append(f"Konzentration: {antrag['klasse']} waere {klasse_wert / kap:.0%} des Kapitals")
    kor = p.get("korrelation") or {}
    gruppe = [x for x in pos if x["symbol"] != antrag["symbol"] and
              (kor.get((antrag["symbol"], x["symbol"])) or kor.get((x["symbol"], antrag["symbol"])) or 0) >= e["korrelation_grenze"]]
    if gruppe and sum(x["risiko_eur"] for x in gruppe) + risiko > kap * e["max_risiko_korreliert_prozent"] / 100 + 0.01:
        g.append("korrelierte Positionen (" + ", ".join(x["symbol"] for x in gruppe) + ") haetten zusammen zu viel Risiko")
    if p.get("kaeufe_heute", 0) >= e["max_kaeufe_pro_tag"]:
        g.append(f"Schutz vor Uebertrading: {p['kaeufe_heute']} Kaeufe heute")
    if p.get("kaeufe_woche", 0) >= e["max_kaeufe_pro_woche"]:
        g.append(f"Schutz vor Uebertrading: {p['kaeufe_woche']} Kaeufe diese Woche")
    if antrag.get("fingerabdruck") and antrag["fingerabdruck"] in (p.get("fingerabdruecke_heute") or set()):
        g.append("doppelte Order (gleicher Fingerabdruck heute schon gesendet)")
    for x in gleich:                     # kein Nachkaufen in Verluste (Anti-Martingale / Verbilligen)
        if x["preis"] < x["einstieg"]:
            g.append(f"{x['symbol']} liegt im Minus - Nachkaufen in Verluste ist gesperrt")
    gesamt = sum(x["wert_eur"] for x in pos) + w
    if gesamt > kap + 0.01:
        g.append("Gesamtengagement waere groesser als das Kapital (Hebel)")
    return not g, g

def positionsgroesse_eur(kapital, risiko_prozent, preis, stop, gap_reserve_prozent, kosten_prozent):
    """Groesster Positionswert, dessen Verlust bis Stop + Gap-Reserve + Kosten das Risikobudget nicht uebersteigt.
    Feste Groesse aus dem Kapital - KEINE Vergroesserung nach Verlusten (kein Martingale)."""
    if not stop or stop >= preis:
        return 0.0
    abstand = (preis - stop) / preis + gap_reserve_prozent / 100 + kosten_prozent / 100
    return kapital * risiko_prozent / 100 / abstand
