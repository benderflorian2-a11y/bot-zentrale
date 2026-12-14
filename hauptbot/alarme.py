"""Alarmsystem - meldet Auffaelliges per Telegram, jeden Anlass nur EINMAL (pro Tag bzw. bis er vorbei ist).
Idee aus day-trader-skill (trader-alerts), angepasst an Krypto (24/7, keine Boersenzeiten).
Alarme INFORMIEREN nur - sie kaufen und verkaufen nie und aendern keine Grenze.

Regeln (Einstellung "alarme", alle Werte aenderbar):
  kursbewegung   Kurs seit gestern um mehr als X % bewegt
  stop_naehe     Kurs weniger als X % ueber dem Stop-Loss (offene Position)
  notbremse      Minus vom Hoechststand hat X (Anteil) der Notbremse erreicht
  spread         Spread im Orderbuch ueber X %
  volumen        Tagesvolumen gestern ueber X-mal dem 20-Tage-Schnitt
  quellen        Datenquellen (Nachrichten, externe Daten) ausgefallen
"""
STANDARD = {"aktiv": True, "kursbewegung_prozent": 5.0, "stop_naehe_prozent": 2.0, "notbremse_anteil": 0.67,
            "spread_prozent": 0.1, "volumen_faktor": 3.0}

def pruefen(regeln, lage, gemeldet, heute):
    """Reine Funktion. lage: dict mit (optional) preis, schluss_gestern, stoppreis, positionswert, drawdown,
    notbremse_prozent, spread, volumen_faktor, quellen_fehler (Liste).
    gemeldet: {alarm_id: datum} - wird kopiert und aktualisiert zurueckgegeben.
    Rueckgabe: (liste_von_meldungen, neues_gemeldet)."""
    r = {**STANDARD, **(regeln or {})}
    neu = dict(gemeldet or {})
    meldungen = []
    if not r["aktiv"]:
        return meldungen, neu

    def melden(aid, text, taeglich=True):
        schon = neu.get(aid)
        if schon and (not taeglich or schon == heute):
            return
        neu[aid] = heute
        meldungen.append(text)

    def zuruecksetzen(aid):
        neu.pop(aid, None)

    p, gestern = lage.get("preis"), lage.get("schluss_gestern")
    if p and gestern:
        bew = p / gestern - 1
        if abs(bew) * 100 >= r["kursbewegung_prozent"]:
            melden("kursbewegung", f"Starke Kursbewegung: {bew:+.1%} seit gestern ({gestern:,.2f} -> {p:,.2f}).")
    sp = lage.get("stoppreis")
    if p and sp and (lage.get("positionswert") or 0) > 0:
        abstand = p / sp - 1
        if abstand * 100 <= r["stop_naehe_prozent"]:
            text = (f"Kurs {p:,.2f} UNTER dem Stop-Loss {sp:,.2f} - Stop-Ausfuehrung pruefen." if abstand < 0 else
                    f"Kurs nahe am Stop-Loss: {p:,.2f}, Stop {sp:,.2f} (nur noch {abstand:.1%} Abstand).")
            melden("stop_naehe", text, taeglich=False)
        elif abstand * 100 > 2 * r["stop_naehe_prozent"]:
            zuruecksetzen("stop_naehe")                 # wieder weit weg -> darf erneut melden
    dd, nb = lage.get("drawdown"), lage.get("notbremse_prozent")
    if dd is not None and nb:
        if dd * 100 >= nb * r["notbremse_anteil"]:
            melden("notbremse", f"Achtung: Bot-Kapital {dd:.2%} unter dem Hoechststand - Notbremse loest bei {nb} % aus.")
    sprd = lage.get("spread")
    if sprd is not None and sprd * 100 > r["spread_prozent"]:
        melden("spread", f"Ungewoehnlich grosser Spread im Orderbuch: {sprd:.3%}.")
    vf = lage.get("volumen_faktor")
    if vf is not None and vf >= r["volumen_faktor"]:
        melden("volumen", f"Ungewoehnliches Handelsvolumen: gestern {vf:.1f}-mal so hoch wie im 20-Tage-Schnitt.")
    q = lage.get("quellen_fehler") or []
    if q:
        melden("quellen", "Datenquellen ausgefallen: " + " | ".join(q[:5]))
    else:
        zuruecksetzen("quellen")
    return meldungen, neu

def volumen_faktor(volumen):
    """Volumen von gestern im Verhaeltnis zum Schnitt der 20 Tage davor (None bei zu wenig Daten)."""
    if not volumen or len(volumen) < 21:
        return None
    schnitt = sum(volumen[-21:-1]) / 20
    return volumen[-1] / schnitt if schnitt > 0 else None
