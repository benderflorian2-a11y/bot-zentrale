"""Risk Analyst: Positionsgroesse aus Kontorisiko, Verlustgrenzen, Notbremse, Leistungsueberwachung,
Pruefung der Einstellungen.

Begriffe (nicht verwechseln):
  Stop-Abstand      = wie weit der Kurs bis zum Stop fallen darf (Strategie v5: 8 % unter Einstieg).
  Risiko pro Trade  = wie viel vom GESAMTEN Bot-Kapital ein Stop hoechstens kosten darf (z. B. 0,25 %).
  Gap-Reserve       = Zuschlag auf den Stop-Abstand fuer Schlupf und Kurspruenge ueber Nacht.
  Positionsgroesse  = Kapital x Risiko pro Trade / (Stop-Abstand + Gap-Reserve).
  Beispiel: 1.000 USDT, 0,25 %, Stop 8 %, Reserve 2 %  ->  2,50 / 0,10 = 25 USDT Position.
"""
import datetime as dt

PAPIER_TAGE_PFLICHT = 30

# ---------- Einstellungen ----------
GRENZEN = {   # Name: (Minimum, Maximum)
    "zugewiesenes_kapital_usdt": (10, 1_000_000),
    "risiko_pro_trade_prozent": (0.01, 5),
    "gap_reserve_prozent": (0, 20),
    "tagesverlust_limit_prozent": (0.05, 20),
    "max_offenes_risiko_prozent": (0.01, 20),
    "notbremse_prozent": (0.5, 50),
    "max_order_usdt": (10, 1_000_000),
    "max_fehler_in_folge": (1, 10),
    "cash_puffer_prozent": (0, 90),
    "max_position_prozent": (1, 100),
    "max_kaeufe_pro_tag": (1, 10),
}

def einstellungen_pruefen(e):
    """Liefert eine Liste von Fehlern. Leer = alles in Ordnung."""
    fehler = []
    for name, (lo, hi) in GRENZEN.items():
        w = e.get(name)
        if not isinstance(w, (int, float)) or isinstance(w, bool):
            fehler.append(f"{name} fehlt oder ist keine Zahl")
        elif not lo <= w <= hi:
            fehler.append(f"{name} = {w} liegt nicht zwischen {lo} und {hi}")
    if e.get("modus") not in ("papier", "testnetz", "echt"):
        fehler.append("modus muss 'papier', 'testnetz' oder 'echt' sein")
    if not fehler and e["max_offenes_risiko_prozent"] < e["risiko_pro_trade_prozent"]:
        fehler.append("max_offenes_risiko_prozent ist kleiner als risiko_pro_trade_prozent")
    return fehler

# ---------- Positionsgroesse ----------
def max_positionswert(kapital, risiko_prozent, stop_abstand, gap_reserve_prozent):
    """Groesster Positionswert, bei dem ein Stop (inkl. Gap-Reserve) hoechstens risiko_prozent kostet."""
    abstand = stop_abstand + gap_reserve_prozent / 100
    if abstand <= 0:
        return 0.0
    return kapital * risiko_prozent / 100 / abstand

def offenes_risiko(positionswert, preis, stoppreis, gap_reserve_prozent):
    """Moeglicher Verlust der offenen Position bis zum Stop plus Gap-Reserve (in USDT)."""
    if positionswert <= 0:
        return 0.0
    abstand = max(0.0, (preis - stoppreis) / preis) if stoppreis else 1.0   # ohne Stop: alles im Risiko
    return positionswert * (abstand + gap_reserve_prozent / 100)

def tagesverlust(wert_vortag, wert_jetzt):
    """Verlust seit dem letzten Tageswert als positiver Anteil (0.01 = 1 %)."""
    if not wert_vortag:
        return 0.0
    return max(0.0, 1 - wert_jetzt / wert_vortag)

def drawdown(hoch, wert):
    return max(0.0, 1 - wert / hoch) if hoch else 0.0

# ---------- Leistungsueberwachung ----------
def runden_aus_verlauf(verlauf):
    """Zerlegt den Kontoverlauf in abgeschlossene Trades (Einstieg bis kompletter Ausstieg) -> Ergebnisse in %."""
    trades, start = [], None
    for vorher, jetzt in zip(verlauf, verlauf[1:]):
        a0, a1 = float(vorher["anteil_coin"]), float(jetzt["anteil_coin"])
        if a0 == 0 and a1 > 0:
            start = float(vorher["konto_usdt"])
        if a0 > 0 and a1 == 0 and start:
            trades.append(float(jetzt["konto_usdt"]) / start - 1)
            start = None
    return trades

def leistung_schlecht(verlauf, letzte=5, grenze=0.5):
    """True, wenn der Profit Factor der letzten 5 abgeschlossenen Trades unter 0,5 liegt."""
    t = runden_aus_verlauf(verlauf)[-letzte:]
    if len(t) < letzte:
        return False, f"erst {len(t)} abgeschlossene Trades"
    gew = sum(x for x in t if x > 0)
    verl = -sum(x for x in t if x < 0)
    pf = gew / verl if verl else float("inf")
    return pf < grenze, f"Profit Factor der letzten {letzte} Trades: {pf:.2f}"

# ---------- Papiertage ----------
def papier_tag_zaehlen(st, version):
    heute = dt.datetime.now(dt.timezone.utc).date().isoformat()
    tage = st.setdefault("papier_tage", {}).setdefault(version, [])
    if heute not in tage:
        tage.append(heute)

def papier_tage(st, version):
    return len(st.get("papier_tage", {}).get(version, []))
