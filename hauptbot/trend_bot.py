"""
Trend-Bot fuer Binance (Spot, kein Hebel)  -  Programmstand 8.8 (Strategie v5)
===========================================================================
Aufruf:
  python trend_bot.py            -> Handelslauf (1x taeglich)
  python trend_bot.py waechter   -> Ueberwachung ohne neue Positionen (stuendlich)
  python trend_bot.py bericht    -> Wochenbericht per Telegram (sonntags)
  python trend_bot.py budget     -> Budget-Uebersicht (Kapital, Risiko, Grenzen)

Bausteine:
  marktdaten.py   Kurse, Datenqualitaet, Orderbuch/Spread/Liquiditaet
  strategien/     Strategie-Versionen (v2, v4, v5)
  risiko.py       Positionsgroesse aus Kontorisiko, Verlustgrenzen, Einstellungspruefung
  risikomanager.py  zentrale Kaufpruefung (letztes Wort), Order-Fingerabdruck
  buchhaltung.py  Bot-eigener Bestand, Abgleich mit dem Konto
  konten.py       Ausfuehrung Papier/Binance, Stop-Orders, Orderstatus
  freigabe.py     Pruefkette fuer Echtgeld (sonst immer Papier)
  journal.py      Trades, Entscheidungen, Kontoverlauf
"""
import json, os, sys, time, shutil, traceback, importlib, datetime as dt
import requests
import marktdaten as md
import risiko, risikomanager, journal, buchhaltung, freigabe, alarme, budget
from datenquellen import pruefung as externe
from nachrichten import system as nachrichten
from konten import PapierKonto, EchtKonto, speichere_json, client_id, runden, TESTNETZ
from kennzahlen import kennzahlen, text

ORDNER = os.path.dirname(os.path.abspath(__file__))
P = lambda name: os.path.join(ORDNER, name)
EINST, ZUSTAND, PAPIER = P("einstellungen.json"), P("zustand.json"), P("papier_konto.json")
VERLAUF, TRADES, ENTSCHEIDUNGEN = P("konto_verlauf.csv"), P("trades.csv"), P("entscheidungen.csv")
LOG, FEHLERLOG, BERICHT = P("protokoll.txt"), P("fehler.log"), P("bericht.txt")
STOPDATEI, PAUSEDATEI, KONTODATEI = P("STOP"), P("PAUSE"), P("KONTO_PRUEFEN")
KAUFPAUSEDATEI = P("KAUFPAUSE")   # von Hand/Telegram: keine neuen Kaeufe, Verkaeufe und Stops laufen weiter
SPERRE, BACKUPS = P("laeuft.lock"), P("backup")
MIN_ORDER, MIN_VERKAUF, SCHWELLE, MAX_ABWEICHUNG = 10, 5, 0.10, 0.01   # Binance: Mindestwert 5 USDT
ERSATZ_STOP = 0.15            # Stop-Abstand fuer Strategien ohne eigenen Stop (v2, v4)

STANDARD = {
    "modus": "papier",
    "coin": "BTC",
    "strategie_version": "v5",
    "zugewiesenes_kapital_usdt": 1000,   # nur dieses Kapital verwaltet der Bot
    "risiko_pro_trade_prozent": 0.25,    # max. Verlust je Trade bezogen auf das Bot-Kapital
    "gap_reserve_prozent": 2.0,          # Zuschlag auf den Stop-Abstand fuer Schlupf/Kursspruenge
    "tagesverlust_limit_prozent": 0.75,  # Verlust seit gestern -> heute keine neuen Kaeufe
    "max_offenes_risiko_prozent": 1.5,   # Summe moeglicher Verluste aller offenen Positionen
    "notbremse_prozent": 3.0,            # Rueckgang vom Hoechststand des Bot-Kapitals -> alles verkaufen, aus
    "max_order_usdt": 1000,
    "cash_puffer_prozent": 10,           # so viel vom Bot-Kapital bleibt immer als USDT frei
    "max_position_prozent": 100,         # groesste Position in % des Bot-Kapitals
    "max_kaeufe_pro_tag": 1,             # Kaeufe pro Tag (Strategie v5 braucht hoechstens einen)
    "max_fehler_in_folge": 3,
    "bei_fehlendem_stop_verkaufen": True,
    "telegram_token": "",
    "telegram_chat_id": "",
    # Optionale externe Daten - alle AUS. Koennen Kaeufe nur verhindern, nie ausloesen.
    "externe_daten": {
        "messari": {"aktiv": False, "kosten_freigegeben": False, "abfragen": []},
        "finviz": {"aktiv": False, "kosten_freigegeben": False},
        "myfxbook": {"aktiv": False},
        "regeln": {"unlock_frist_tage": 14, "unlock_schwelle_prozent": 1.0, "konflikt_toleranz": 0.02}
    },
    # Nachrichten- und Terminschutz - AUS. Pausiert nur Kaeufe, kauft/verkauft nie selbst.
    "nachrichten": {"aktiv": False},
    # Alarme per Telegram (nur Information, jeder Anlass einmal) - Werte siehe alarme.py
    "alarme": dict(alarme.STANDARD),
    "tagesbericht": True,                # nach jedem Handelslauf ein kurzer Bericht per Telegram
    "hebel_test": [2, 3],                # Schattenkonten mit Hebel - NUR Spielgeld, nie echte Orders
    "mehrcoin_test": True,               # Schattenkonto Ausbruch auf 8 Coins - NUR Spielgeld
    "arena": True,                       # 10 Spielgeld-Bots, Verlierer scheiden aus, Nachfolger erben Fehlerbuch
    "nebenkonto": True,                  # Spielgeld-Nebenkonto Gold / S&P 500 / NASDAQ / Oel
    "dauer_arena": True,                 # 12 Spielgeld-Bots stuendlich, 30 Coins, long+short mit Hebel (nie Orders)
    "github_seite": "benderflorian2-a11y/bot-zentrale"   # Live-Seite (GitHub Pages); leer = aus
}

# ---------- Hilfen ----------
def utc_heute():
    return dt.datetime.now(dt.timezone.utc).date().isoformat()

def log(t):
    z = f"{dt.datetime.now():%Y-%m-%d %H:%M}  {t}"
    print(z)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(z + "\n")

def lade_json(pfad, standard):
    if not os.path.exists(pfad):
        speichere_json(pfad, standard)
        return dict(standard)
    with open(pfad, encoding="utf-8") as f:
        return {**standard, **json.load(f)}

def telegram(e, nachricht):
    if e.get("telegram_token") and e.get("telegram_chat_id"):
        try:
            requests.post(f"https://api.telegram.org/bot{e['telegram_token']}/sendMessage",
                          data={"chat_id": e["telegram_chat_id"], "text": nachricht}, timeout=15)
        except Exception:
            log("Telegram-Nachricht konnte nicht gesendet werden.")

def alarm(e, t):
    log(f"ALARM: {t}")
    telegram(e, f"Trend-Bot: {t}")

def abschalten(e, grund, st=None):
    open(STOPDATEI, "w").close()
    if st is not None:
        st["fehler_in_folge"] = 0
    alarm(e, f"BOT ABGESCHALTET - {grund} Zum Neustart Datei STOP loeschen.")

def konto_sperren(e, gruende):
    with open(KONTODATEI, "w", encoding="utf-8") as f:
        f.write("\n".join(gruende) + "\n")
    alarm(e, "NEUE ORDERS GESPERRT - unerwartete Kontoveraenderung: " + " | ".join(gruende)
          + " Nach Pruefung Datei KONTO_PRUEFEN loeschen.")

def backup():
    ziel = os.path.join(BACKUPS, dt.date.today().isoformat())
    os.makedirs(ziel, exist_ok=True)
    for f in (ZUSTAND, PAPIER, VERLAUF, TRADES, ENTSCHEIDUNGEN, LOG, FEHLERLOG):   # ohne Einstellungen (Token)
        if os.path.exists(f):
            shutil.copy2(f, ziel)
    for alt in sorted(os.listdir(BACKUPS))[:-30]:
        shutil.rmtree(os.path.join(BACKUPS, alt), ignore_errors=True)

def strategie(version):
    return importlib.import_module(f"strategien.{version}")

def stop_ausgeloest(st, version):
    s = strategie(version)
    if hasattr(s, "gestoppt"):
        s.gestoppt(st.setdefault("strategie_zustand", {}))

def schluessel(dienst="trendbot"):
    try:
        import keyring
    except ImportError:
        raise RuntimeError("Paket 'keyring' fehlt. Bitte 'pip install keyring' ausfuehren.")
    k, s = keyring.get_password(dienst, "api_key"), keyring.get_password(dienst, "api_secret")
    if not k or not s:
        ziel = "testnetz" if dienst.endswith("testnetz") else "binance"
        raise RuntimeError(f"Keine API-Schluessel im Tresor. Bitte 'python schluessel_einrichten.py {ziel}' ausfuehren.")
    return k, s

def modus_von(konto):
    return "papier" if konto.papier else ("testnetz" if getattr(konto, "testnetz", False) else "echt")

def konto_oeffnen(e, st, melden=True):
    """Echtgeld NUR bei gueltiger Freigabe (freigabe.py). Sonst immer Papier.
    Testnetz: echte Binance-Technik mit Spielgeld (testnet.binance.vision, eigene Test-Schluessel)."""
    symbol = e["coin"] + "USDT"
    if e["modus"] == "testnetz":
        return EchtKonto(symbol, *schluessel("trendbot-testnetz"), basis=TESTNETZ)
    if e["modus"] == "echt":
        ok, gruende = freigabe.pruefen(e, st, ORDNER)
        if ok:
            return EchtKonto(symbol, *schluessel())
        if melden:
            alarm(e, "Echtgeld GESPERRT - Bot handelt mit Spielgeld. Gruende: " + " | ".join(gruende))
    return PapierKonto(PAPIER, e["zugewiesenes_kapital_usdt"], e["coin"])

def ausfuehrung_pruefen(e, seite, erg, erwartet):
    if erg["status"] != "FILLED":
        alarm(e, f"{seite}-Auftrag nicht vollstaendig ausgefuehrt: Status {erg['status']}, "
                 f"ausgefuehrt {erg['menge']:.8f}. Gebucht wird nur die ausgefuehrte Menge.")
    if erg["menge"] and abs(erg["preis"] / erwartet - 1) > MAX_ABWEICHUNG:
        alarm(e, f"{seite}: Ausfuehrungspreis {erg['preis']:,.2f} weicht ueber 1 % vom erwarteten {erwartet:,.2f} ab.")

def auftrag(e, st, konto, seite, p, version, grund, betrag=None, menge=None):
    """Sendet einen Auftrag mit Absturz-/Verbindungsschutz: die Kennung wird VOR dem Senden gespeichert,
    damit ein Auftrag nach einem Abbruch beim naechsten Lauf gefunden und gebucht wird."""
    if not risikomanager.freigabe_pruefen(st, seite, e["coin"] + "USDT", betrag=betrag, menge=menge):
        raise RuntimeError("Kauf ohne passende Freigabe des Risikomanagers - NICHT gesendet")
    cid = client_id("B" if seite == "BUY" else "S")
    st["offene_order"] = cid
    st["letzter_handelstag"] = utc_heute()
    speichere_json(ZUSTAND, st)
    erg = konto.kaufen(betrag, p, cid) if seite == "BUY" else konto.verkaufen(menge, p, cid)
    buchhaltung.buchen(st["buch"], erg)
    st["offene_order"] = None
    speichere_json(ZUSTAND, st)
    journal.trade(TRADES, modus_von(konto), version, seite, erg, p, grund)
    ausfuehrung_pruefen(e, seite, erg, p)
    return erg

def offene_order_klaeren(e, st, konto, version):
    """Nach Absturz/Verbindungsabbruch: wurde der letzte Auftrag doch ausgefuehrt?"""
    cid = st.get("offene_order")
    if not cid:
        return
    erg = konto.order_status(cid)
    if erg and erg["menge"] > 0:
        buchhaltung.buchen(st["buch"], erg)
        journal.trade(TRADES, modus_von(konto), version,
                      "BUY" if erg["coin_netto"] > 0 else "SELL", erg, erg["preis"], "nach Abbruch nachgebucht")
        alarm(e, f"Auftrag {cid} wurde trotz Abbruch ausgefuehrt und jetzt gebucht ({erg['menge']:.8f}).")
    else:
        log(f"Auftrag {cid} wurde nicht ausgefuehrt (nach Abbruch geprueft).")
    st["offene_order"] = None

def stop_fills_verarbeiten(e, st, konto, version, tief=None, eroeffnung=None):
    """Bucht ausgefuehrte Stop-Orders (auch teilweise)."""
    if konto.papier:
        if tief is None:
            return
        for cid, erg in konto.stops_pruefen(tief, eroeffnung):
            buchhaltung.buchen(st["buch"], erg)
            journal.trade(TRADES, "papier", version, "SELL", erg, erg["preis"], "Stop-Loss")
            alarm(e, f"[PAPIER] Stop-Loss ausgefuehrt zu {erg['preis']:,.2f}.")
            stop_ausgeloest(st, version)
            st["stop_id"], st["stop_gebucht"] = None, 0.0
        return
    cid = st.get("stop_id")
    if not cid:
        return
    erg = konto.order_status(cid)
    if not erg or erg["menge"] <= st.get("stop_gebucht", 0.0):
        return
    neu = erg["menge"] - st.get("stop_gebucht", 0.0)
    anteil = neu / erg["menge"]
    teil = {k: (v * anteil if isinstance(v, float) and k not in ("preis",) else v) for k, v in erg.items()}
    teil["menge"] = neu
    buchhaltung.buchen(st["buch"], teil)
    st["stop_gebucht"] = erg["menge"]
    journal.trade(TRADES, modus_von(konto), version, "SELL", teil, teil["preis"], f"Stop-Loss ({erg['status']})")
    alarm(e, f"Stop-Loss bei Binance ausgefuehrt: {neu:.8f} zu {teil['preis']:,.2f} ({erg['status']}).")
    if erg["status"] == "FILLED":
        stop_ausgeloest(st, version)
        st["stop_id"], st["stop_gebucht"] = None, 0.0

def stoppreis_fuer(strat, st):
    sp = strat.stoppreis(st.setdefault("strategie_zustand", {})) if hasattr(strat, "stoppreis") else None
    if sp is None and st["buch"].get("einstieg"):
        sp = st["buch"]["einstieg"] * (1 - ERSATZ_STOP)
    return sp

def stop_sicherstellen(e, st, konto, strat, p):
    """Prueft nach JEDER Ausfuehrung und bei jedem Lauf: liegt genau ein Bot-Stop ueber der Bot-Menge?
    Kann er nicht gesetzt werden: kritischer Fehler, keine neuen Positionen, Position wird geschlossen."""
    menge = float(runden(st["buch"]["coin"], konto.schritt))
    bot_stops = [o for o in konto.offene_orders() if str(o.get("clientOrderId", "")).startswith("tb")
                 and o.get("type", "STOP_LOSS") in ("STOP_LOSS", "STOP_LOSS_LIMIT")]
    if menge * p < MIN_VERKAUF:                       # Rest unter 5 USDT: an der Boerse nicht handelbar
        if menge > 0:
            log(f"Rest von {menge:.8f} {konto.coin if hasattr(konto, 'coin') else ''} ({menge * p:.2f} USDT) ist zu klein fuer Stop/Verkauf.")
        if bot_stops:
            konto.stops_loeschen()
        st["stop_id"], st["schutz_fehlt"] = None, False
        return True
    sp = stoppreis_fuer(strat, st)
    passt = (len(bot_stops) == 1 and abs(float(bot_stops[0]["origQty"]) - menge) <= konto.schritt
             and sp and abs(float(bot_stops[0]["stopPrice"]) / sp - 1) < 0.005)
    if passt:
        st["schutz_fehlt"] = False
        return True
    if st.get("stop_id") and not bot_stops:
        alarm(e, "Stop-Loss fehlte bei der Boerse - wird neu gesetzt.")
    for versuch in range(2):
        try:
            konto.stops_loeschen()
            if sp is None or sp >= p:
                raise RuntimeError(f"kein gueltiger Stop-Kurs (Stop {sp}, Preis {p:,.2f})")
            st["stop_id"], st["stop_gebucht"] = konto.stop_setzen(menge, sp), 0.0
            kontrolle = [o for o in konto.offene_orders() if o.get("clientOrderId") == st["stop_id"]]
            if kontrolle and abs(float(kontrolle[0]["origQty"]) - menge) <= konto.schritt:
                st["schutz_fehlt"] = False
                log(f"{'[PAPIER] ' if konto.papier else ''}Stop-Loss aktiv: {menge:.8f} bei {sp:,.2f}.")
                return True
        except Exception as x:
            log(f"Stop-Versuch {versuch + 1} fehlgeschlagen: {x}")
    st["schutz_fehlt"] = True
    alarm(e, "KRITISCH: Stop-Loss konnte nicht gesetzt werden - keine neuen Positionen.")
    if e.get("bei_fehlendem_stop_verkaufen", True):
        try:
            auftrag(e, st, konto, "SELL", p, e["strategie_version"], "Schutz fehlt - Position geschlossen",
                    menge=menge)
            alarm(e, "Position ohne Stop-Schutz wurde vorsorglich verkauft.")
        except Exception as x:
            alarm(e, f"KRITISCH: Vorsorglicher Verkauf fehlgeschlagen: {x}")
    return False

def stundenkurse(symbol):
    """Preis zu einem Zeitpunkt (Stundenkerzen der letzten ~8 Tage) - fuer 'bereits eingepreist?'."""
    try:
        k = md.hole(f"{md.DATEN_API}/klines", {"symbol": symbol, "interval": "1h", "limit": 200})
    except md.VerbindungsFehler:
        return None
    stunden = {int(x[0]) // 3_600_000: float(x[4]) for x in k}
    return lambda t: stunden.get(int(t.timestamp()) // 3_600_000)

def nachrichtenlage(e, st, symbol, p):
    """Ruft das Nachrichtensystem ab (wenn aktiv) und meldet neue Warnungen einmalig per Telegram."""
    if not (e.get("nachrichten") or {}).get("aktiv"):
        return None
    lage_ = nachrichten.lage(e, ORDNER, preis_zu=stundenkurse(symbol), preis_jetzt=p)
    for text_ in nachrichten.neue_warnungen(lage_, st.setdefault("nachrichten_gemeldet", [])):
        alarm(e, "Nachrichten: " + text_)
    return lage_

def alarme_pruefen(e, st, symbol, p, strat, extra=None):
    """Sammelt die Lage und meldet neue Alarme. Fehler hier stoppen nie den Handel."""
    try:
        buch = st.get("buch") or {}
        wert = buchhaltung.wert(buch, p) if buch else None
        lage_a = {"preis": p, "schluss_gestern": st.get("schluss_gestern"),
                  "stoppreis": stoppreis_fuer(strat, st) if buch else None,
                  "positionswert": buch.get("coin", 0) * p,
                  "drawdown": risiko.drawdown(st.get("hoch"), wert) if wert else None,
                  "notbremse_prozent": e["notbremse_prozent"]}
        try:
            lage_a["spread"] = md.spread(symbol)
        except Exception as x:
            lage_a["quellen_fehler"] = [f"Orderbuch: {x}"]
        lage_a.update(extra or {})
        texte, st["alarme_gemeldet"] = alarme.pruefen(e.get("alarme"), lage_a, st.get("alarme_gemeldet"), utc_heute())
        for t_ in texte:
            alarm(e, t_)
    except Exception as x:
        log(f"Alarmsystem: {x}")

def kontoabgleich(e, st, konto):
    usdt_ex, coin_ex = konto.bestand()
    schritt = getattr(konto, "schritt", 1e-8)
    probleme = buchhaltung.abgleich(st["buch"], usdt_ex, coin_ex, schritt, konto.offene_orders())
    if probleme:
        konto_sperren(e, probleme)
    return usdt_ex, probleme

# ---------- Handelslauf ----------
def handel(e, st):
    fehler = risiko.einstellungen_pruefen(e)
    if fehler:
        alarm(e, "Einstellungen ungueltig - kein Handel: " + " | ".join(fehler))
        return
    version = e["strategie_version"]
    strat = strategie(version)
    konto = konto_oeffnen(e, st)
    tag = "[PAPIER] " if konto.papier else ("[TESTNETZ] " if getattr(konto, "testnetz", False) else "")
    modus = modus_von(konto)
    symbol, heute = e["coin"] + "USDT", utc_heute()

    if not konto.papier and not getattr(konto, "testnetz", False) and konto.auszahlung_erlaubt():
        abschalten(e, "Der API-Schluessel erlaubt Auszahlungen. Bitte bei Binance deaktivieren.")
        return

    d = md.kursdaten(symbol)
    p = d["preis"]
    if "buch" not in st or st["buch"].get("modus") != modus:
        if not konto.papier and any(str(o.get("clientOrderId", "")).startswith("tb") for o in konto.offene_orders()):
            konto_sperren(e, ["Bot-Buch fehlt (zustand.json verloren?), aber bei Binance liegen noch Bot-Orders. "
                              "zustand.json aus dem Ordner backup zurueckspielen."])
            return
        u, c = konto.bestand()
        st["buch"] = buchhaltung.neu(e["zugewiesenes_kapital_usdt"], u, c, konto.papier)
        st["buch"]["modus"] = modus
        st["hoch"] = st["buch"]["start"]
        log(f"{tag}Bot-Buch angelegt: {st['buch']['usdt']:.2f} USDT zugewiesen, vorhandene Coins bleiben unangetastet.")

    offene_order_klaeren(e, st, konto, version)
    stop_fills_verarbeiten(e, st, konto, version, d["tief_gestern"], d["eroeffnung_gestern"])
    usdt_ex, probleme = kontoabgleich(e, st, konto)
    if os.path.exists(KONTODATEI):
        journal.entscheidung(ENTSCHEIDUNGEN, modus, version, p, 0, 0, "-", "NO TRADE",
                             "Konto muss geprueft werden (Datei KONTO_PRUEFEN)")
        log(f"{tag}NO TRADE - Konto gesperrt bis zur Pruefung.")
        return

    buch = st["buch"]
    z = st.setdefault("strategie_zustand", {})

    # Kurs schon unter dem Stop (z. B. Kurssprung, Stop nicht ausgefuehrt)? -> sofort verkaufen
    sp_akt = stoppreis_fuer(strat, st)
    if sp_akt and buch["coin"] * p >= MIN_VERKAUF and p <= sp_akt:
        auftrag(e, st, konto, "SELL", p, version, "Stop-Loss (Kurs unter Stop)", menge=buch["coin"])
        alarm(e, f"{tag}Kurs {p:,.2f} unter Stop {sp_akt:,.2f} - Position verkauft.")
        stop_ausgeloest(st, version)

    # Notbremse ueber das gesamte Bot-Kapital
    wert = buchhaltung.wert(buch, p)
    st["hoch"] = max(st.get("hoch") or wert, wert)
    dd = risiko.drawdown(st["hoch"], wert)
    if dd >= e["notbremse_prozent"] / 100:
        if buch["coin"] * p >= MIN_VERKAUF:
            auftrag(e, st, konto, "SELL", p, version, "Notbremse", menge=buch["coin"])
        abschalten(e, f"Notbremse: Bot-Kapital {dd:.1%} unter Hoechststand, alles verkauft.", st)
        return

    # Nachrichten- und Terminlage (nur Schutz: kann Kaeufe pausieren)
    try:
        lage_n = nachrichtenlage(e, st, symbol, p)
    except Exception as x:                     # im Zweifel sicher: keine Kaeufe
        lage_n = {"kauf_erlaubt": False, "gruende": [f"Nachrichtensystem-Fehler: {x}"]}

    st["schluss_gestern"] = d["schluss"][-1]
    quellen_fehler = [g for g in (lage_n or {}).get("gruende", []) if "Wartezustand" in g or "Fehler" in g]
    alarme_pruefen(e, st, symbol, p, strat, {"volumen_faktor": alarme.volumen_faktor(d.get("volumen")),
                                             "quellen_fehler": quellen_fehler})

    # Entscheidung
    ziel, grund = strat.ziel(d["schluss"], z)
    if e.get("hebel_test") and (konto.papier or getattr(konto, "testnetz", False)):
        try:                                    # nur Schattenrechnung, sendet nie eine Order
            import hebel_schatten
            hebel_schatten.aktualisieren(st, e["hebel_test"], 0.0 if z.get("gestoppt") else ziel, p,
                                         d["tief_gestern"], st["buch"]["start"])
        except Exception as x:
            log(f"Hebel-Test: {x}")
    if e.get("mehrcoin_test") and (konto.papier or getattr(konto, "testnetz", False)):
        try:                                    # nur Schattenrechnung, sendet nie eine Order
            import mehrcoin_schatten
            m = mehrcoin_schatten.aktualisieren(st, md.hole, st["buch"]["start"], e["risiko_pro_trade_prozent"])
            if m.get("fehler"):
                log("Mehr-Coin-Test: " + " | ".join(m["fehler"][:3]))
        except Exception as x:
            log(f"Mehr-Coin-Test: {x}")
    if (e.get("arena") or e.get("nebenkonto")) and (konto.papier or getattr(konto, "testnetz", False)):
        import fehlerbuch
        fb = fehlerbuch.Fehlerbuch(P("fehlerbuch.jsonl"))
        if e.get("arena"):
            try:                                # Bot-Arena: nur Spielgeld, sendet nie Orders
                import arena
                a = arena.tageslauf(st, md.hole, st["buch"]["start"], e["risiko_pro_trade_prozent"], fb)
                fehler = [f for b in a["bots"] for f in b["konto"].get("fehler", [])]
                if fehler:
                    log("Arena: " + " | ".join(sorted(set(fehler))[:3]))
            except Exception as x:
                log(f"Arena: {x}")
        if e.get("nebenkonto"):
            try:                                # Nebenkonto Gold/Aktien/Oel: nur Spielgeld
                import nebenkonto
                nebenkonto.tageslauf(st, md.hole, st["buch"]["start"], e["risiko_pro_trade_prozent"], fb)
            except Exception as x:
                log(f"Nebenkonto: {x}")
        fb.speichern()
    if os.path.exists(PAUSEDATEI):
        ziel, grund = 0.0, "PAUSE aktiv (schlechte Leistung)"
    stop_abstand = getattr(strat, "STOP_PROZENT", ERSATZ_STOP)
    # Stop fuer einen Kauf heute: Strategie-Stop (v5: Einstieg = gestriger Schluss), sonst Ersatz-Stop.
    # NEUE Position: liegt der Kurs heute ueber dem Einstieg, ist der echte Abstand groesser -> Groesse danach.
    # Nachkauf in bestehende Position (1/3 -> 2/3 -> voll): Groesse wie bisher (validiert); das Gesamtrisiko
    # begrenzt max_offenes_risiko_prozent. (Echter Abstand auch fuer Nachkaeufe kostete im Backtest
    # ~80 % des Gewinns - siehe AENDERUNGEN.txt.)
    neue_position = buch["coin"] * p < MIN_VERKAUF
    sp_kauf = stoppreis_fuer(strat, st) or p * (1 - stop_abstand)
    abstand_eff = max(stop_abstand, (p - sp_kauf) / p) if (neue_position and sp_kauf < p) else stop_abstand
    max_pos = min(wert, risiko.max_positionswert(wert, e["risiko_pro_trade_prozent"], abstand_eff,
                                                 e["gap_reserve_prozent"]))
    ziel_wert = ziel * max_pos
    ist_wert = buch["coin"] * p
    diff = ziel_wert - ist_wert
    vortag = [v for v in journal.lies(VERLAUF) if v["datum"] < dt.date.today().isoformat()]
    tv = risiko.tagesverlust(float(vortag[-1]["konto_usdt"]) if vortag else None, wert)
    log(f"{tag}{symbol} {d['schluss'][-1]:,.2f} | {version}: Ziel {ziel:.0%} von max. {max_pos:.2f} USDT "
        f"(= {ziel_wert:.2f}), gehalten {ist_wert:.2f} ({grund}) | Bot-Kapital {wert:.2f} USDT, "
        f"{dd:.1%} unter Hoechststand")

    aktion, warum = "NO TRADE", ""
    verkauf = diff < 0 and (ziel == 0 or -diff >= SCHWELLE * max_pos)
    kauf = diff > 0 and diff >= SCHWELLE * max_pos
    if not kauf and not verkauf:
        warum = "Abweichung zu klein"
    elif verkauf:
        menge = buch["coin"] if ziel == 0 else min(buch["coin"], -diff / p)
        if menge * p < MIN_VERKAUF:
            warum = f"Verkauf waere kleiner als {MIN_VERKAUF} USDT (Boersen-Mindestwert)"
        elif st.get("letzter_handelstag") == heute or konto.heute_gehandelt():
            warum = "heute wurde schon gehandelt (Schutz vor doppelten Orders)"
        else:
            erg = auftrag(e, st, konto, "SELL", p, version, grund, menge=menge)
            aktion, warum = "VERKAUF", f"{erg['menge']:.8f} zu {erg['preis']:,.2f}"
            alarm(e, f"{tag}VERKAUFT: {erg['menge']:.8f} {e['coin']} zu {erg['preis']:,.2f}. Grund: {grund}.")
    else:
        betrag = min(diff, e["max_order_usdt"], buch["usdt"], usdt_ex)
        risiko_nach = risiko.offenes_risiko(ist_wert + betrag, p, sp_kauf, e["gap_reserve_prozent"])
        kontext = {"neue_position": neue_position, "betrag": betrag, "preis": p, "stoppreis": sp_kauf, "wert": wert, "ist_wert": ist_wert,
                   "buch_usdt": buch["usdt"], "min_order": MIN_ORDER, "schutz_fehlt": st.get("schutz_fehlt"),
                   "preis_auffaellig": d["preis_auffaellig"], "tagesverlust": tv, "risiko_nach": risiko_nach,
                   "kaeufe_heute": sum(1 for x in journal.lies(TRADES) if x["seite"] == "BUY" and x["zeit"][:10] == heute),
                   "heute_gehandelt": st.get("letzter_handelstag") == heute}
        def kaufpause():
            return "Kaufpause von Hand (Telegram /pause) - mit /weiter aufheben" if os.path.exists(KAUFPAUSEDATEI) else None
        def boerse():
            return "heute wurde schon gehandelt (laut Boerse)" if konto.heute_gehandelt() else None
        def orderbuch():
            ok, info = md.markt_handelbar(symbol, betrag, "BUY")
            return None if ok else f"Markt nicht handelbar: {info}"
        def extern():
            ok, gr, _ = externe.kauf_pruefen(e, e["coin"], ORDNER, P("externe_daten.jsonl"))
            return None if ok else "Externe Daten: " + " | ".join(gr)
        def news():
            return None if not lage_n or lage_n["kauf_erlaubt"] else "Nachrichten: " + " | ".join(lage_n["gruende"])
        erlaubt, gruende = risikomanager.kauf_pruefen(kontext, e, (kaufpause, boerse, orderbuch, extern, news))
        grund_sperre = None if erlaubt else " | ".join(gruende)
        if erlaubt:
            risikomanager.freigeben(st, "BUY", symbol, betrag=betrag)
        if grund_sperre:
            warum = grund_sperre
        else:
            erg = auftrag(e, st, konto, "BUY", p, version, grund, betrag=betrag)
            aktion, warum = "KAUF", (f"{erg['menge']:.8f} zu {erg['preis']:,.2f}, Risiko bei Stop "
                                     f"{risiko_nach:.2f} USDT ({risiko_nach / wert:.2%} des Kapitals)")
            alarm(e, f"{tag}GEKAUFT: {erg['menge']:.8f} {e['coin']} zu {erg['preis']:,.2f} "
                     f"({erg['wert_usdt']:.2f} USDT). Grund: {grund}.")
    if aktion == "NO TRADE":
        log(f"{tag}NO TRADE - {warum}.")
    journal.entscheidung(ENTSCHEIDUNGEN, modus, version, p, ziel_wert / wert if wert else 0,
                         ist_wert / wert if wert else 0, grund, aktion, warum)

    stop_sicherstellen(e, st, konto, strat, p)

    wert = buchhaltung.wert(st["buch"], p)
    journal.verlauf(VERLAUF, wert, st["buch"]["coin"] * p / wert if wert else 0, version)
    if konto.papier:
        risiko.papier_tag_zaehlen(st, version)
        log(f"[PAPIER] Bot-Kapital: {wert:.2f} USDT (Start: {st['buch']['start']:.2f} USDT)")
    schlecht, info = risiko.leistung_schlecht(journal.lies(VERLAUF))
    if schlecht and not os.path.exists(PAUSEDATEI):
        open(PAUSEDATEI, "w").close()
        alarm(e, f"Strategie {version} automatisch PAUSIERT: {info}. Wieder einschalten: Datei PAUSE loeschen.")
    if e.get("tagesbericht", True):
        try:
            import tagesbericht
            telegram(e, tagesbericht.text(st, journal.lies(VERLAUF), journal.lies(TRADES),
                                          journal.lies(ENTSCHEIDUNGEN), e["coin"], version, ordner=ORDNER))
        except Exception as x:
            log(f"Tagesbericht: {x}")

# ---------- Waechter (stuendlich, eroeffnet nie Positionen) ----------
def waechter(e, st):
    if "buch" not in st:
        print("Waechter: noch kein Handelslauf - nichts zu pruefen.")
        return
    symbol = e["coin"] + "USDT"
    version = e["strategie_version"]
    p = md.preis(symbol)                                   # prueft zugleich die Internetverbindung
    konto = konto_oeffnen(e, st, melden=False)
    offene_order_klaeren(e, st, konto, version)
    stop_fills_verarbeiten(e, st, konto, version, p, p)
    kontoabgleich(e, st, konto)
    if not os.path.exists(KONTODATEI):
        stop_sicherstellen(e, st, konto, strategie(version), p)
    quellen_fehler = []
    try:
        lage_n = nachrichtenlage(e, st, symbol, p)
        quellen_fehler = [g for g in (lage_n or {}).get("gruende", []) if "Wartezustand" in g]
    except Exception as x:
        log(f"Nachrichtensystem im Waechter: {x}")
        quellen_fehler = [f"Nachrichtensystem: {x}"]
    alarme_pruefen(e, st, symbol, p, strategie(version), {"quellen_fehler": quellen_fehler})
    print(f"Waechter ok ({p:,.2f})")

# ---------- Budget-Uebersicht ----------
def budget_text(e, st, p=None):
    if "buch" not in st:
        return "Budget: noch kein Handelslauf."
    p = p or md.preis(e["coin"] + "USDT")
    vortag = [v for v in journal.lies(VERLAUF) if v["datum"] < dt.date.today().isoformat()]
    b = budget.uebersicht(e, st, p, stoppreis_fuer(strategie(e["strategie_version"]), st), journal.lies(TRADES),
                          float(vortag[-1]["konto_usdt"]) if vortag else None)
    return budget.text(b, e["coin"])

# ---------- Wochenbericht ----------
def bericht(e, st):
    v = journal.lies(VERLAUF)
    if len(v) < 2:
        log("Bericht: noch zu wenig Daten.")
        return
    t = journal.lies(TRADES)
    woche = (dt.date.today() - dt.timedelta(days=7)).isoformat()
    t7 = [x for x in t if x["zeit"][:10] >= woche]
    werte = [float(x["konto_usdt"]) for x in v]
    k = kennzahlen(werte, [float(x["anteil_coin"]) for x in v], sum(float(x["gebuehr_usdt"]) for x in t))
    w7 = [float(x["konto_usdt"]) for x in v if x["datum"] >= woche]
    status = ("ABGESCHALTET" if os.path.exists(STOPDATEI) else "KONTO GESPERRT" if os.path.exists(KONTODATEI)
              else "PAUSIERT" if os.path.exists(PAUSEDATEI)
              else "KAUFPAUSE (von Hand)" if os.path.exists(KAUFPAUSEDATEI) else "aktiv")
    zeilen = [f"WOCHENBERICHT {dt.date.today():%d.%m.%Y} - Strategie {e['strategie_version']} ({e['modus']})",
              f"Bot-Kapital: {werte[-1]:.2f} USDT" + (f" | Woche: {w7[-1] / w7[0] - 1:+.1%}" if len(w7) > 1 else ""),
              f"Trades diese Woche: {len(t7)}",
              *[f"  {x['zeit']} {x['seite']} {float(x['wert_usdt']):.2f} USDT zu {float(x['preis_ausgefuehrt']):,.2f}" for x in t7],
              f"Status: {status}", text("Seit Start", k)]
    lagen = os.path.join(ORDNER, "nachrichten_lage.jsonl")
    if os.path.exists(lagen):
        with open(lagen, encoding="utf-8") as f:
            l7 = [json.loads(z) for z in f if z.strip() and json.loads(z)["zeit"][:10] >= woche]
        if l7:
            zeilen.append(f"Nachrichten: {sum(1 for x in l7 if not x['kauf_erlaubt'])} von {len(l7)} Pruefungen "
                          f"mit Kaufpause; letzte Gruende: {' | '.join(l7[-1]['gruende']) or 'keine'}")
    try:
        zeilen.append(budget_text(e, st))
    except Exception as x:
        zeilen.append(f"Budget nicht verfuegbar: {x}")
    entsch = [x for x in journal.lies(ENTSCHEIDUNGEN) if x["zeit"][:10] >= woche and x["aktion"] == "NO TRADE"]
    if entsch:
        haeufig = {}
        for x in entsch:
            g = x["begruendung"].split(" | ")[0][:70]
            haeufig[g] = haeufig.get(g, 0) + 1
        zeilen.append("Warum nicht gehandelt (Woche): " + "; ".join(f"{n}x {g}" for g, n in
                                                               sorted(haeufig.items(), key=lambda a: -a[1])[:3]))
    nachricht = "\n".join(zeilen)
    with open(BERICHT, "w", encoding="utf-8") as f:
        f.write(nachricht + "\n")
    telegram(e, nachricht)
    print(nachricht)

# ---------- Dauer-Arena (stuendlich, nur Spielgeld, sendet nie Orders) ----------
def dauer_arena_lauf(st, e=None):
    e = e or {}
    try:
        import dauer_arena, fehlerbuch
        fb = fehlerbuch.Fehlerbuch(P("dauer_fehlerbuch.jsonl"))
        vorher = (st.get("dauer_arena") or {}).get("laeufe", 0)
        a = dauer_arena.stundenlauf(st, md.hole, fb, friedhof_datei=P("dauer_friedhof.txt"))
        fb.speichern()
        import uebersicht
        if a["laeufe"] > vorher:
            uebersicht.verlauf_anhaengen(P("dauer_verlauf.csv"), a, a["stunde"])
        seite = uebersicht.erstellen(st, ORDNER)
        if e.get("github_seite"):
            import veroeffentlichen
            tok = veroeffentlichen.token()
            if tok:
                try:
                    veroeffentlichen.hochladen(seite, e["github_seite"], tok)
                except Exception as x:
                    log(f"Live-Seite: {x}")
        fehler = sorted({f for b in a["bots"] for f in b.get("fehler", [])})
        if fehler:
            log("Dauer-Arena: " + " | ".join(fehler[:3]))
        bester = max(a["bots"], key=lambda b: b["wert"])
        print(f"Dauer-Arena ok: {sum(len(b['pos']) for b in a['bots'])} offene Positionen, "
              f"bester {dauer_arena.name_von(bester)} {bester['wert']:.0f}")
    except Exception as x:
        log(f"Dauer-Arena: {x}")

# ---------- Start ----------
def wach_halten():
    """Windows: waehrend des Laufs nicht einschlafen. Nach einem Weck-Zeitgeber schickt Windows den PC sonst nach
    ca. 2 Minuten ohne Eingabe wieder schlafen - auch mitten im Lauf. Endet automatisch mit dem Programm."""
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    except Exception:
        pass

def main(aufgabe="handel"):
    wach_halten()
    if os.path.exists(SPERRE) and time.time() - os.path.getmtime(SPERRE) < 3600:
        print("Ein anderer Lauf ist noch aktiv - beendet.")
        return
    e = lade_json(EINST, STANDARD)
    for feld, var in (("telegram_token", "TELEGRAM_TOKEN"), ("telegram_chat_id", "TELEGRAM_CHAT_ID")):
        if os.environ.get(var):                    # Cloud (GitHub Actions): Telegram-Daten aus geheimen Variablen
            e[feld] = os.environ[var]
    if os.path.exists(SPERRE):
        alarm(e, "Der letzte Lauf wurde nicht sauber beendet (Absturz?). Offene Auftraege werden geprueft.")
    open(SPERRE, "w").close()
    try:
        st = lade_json(ZUSTAND, {"hoch": None, "fehler_in_folge": 0})
        if aufgabe == "bericht":
            bericht(e, st)
            return
        if aufgabe == "budget":
            print(budget_text(e, st))
            return
        if os.path.exists(STOPDATEI):
            log("NOT-AUS aktiv (Datei STOP gefunden) - kein Handel.")
            return
        if aufgabe == "handel":
            backup()
        try:
            (waechter if aufgabe == "waechter" else handel)(e, st)
            if aufgabe == "handel":
                st["fehler_in_folge"] = 0
        except (md.DatenFehler, md.VerbindungsFehler) as x:
            if aufgabe == "handel":
                st["fehler_in_folge"] = st.get("fehler_in_folge", 0) + 1
            alarm(e, f"{'Waechter' if aufgabe == 'waechter' else 'Kein Handel heute'}: {x}")
        except Exception as x:
            if aufgabe == "handel":
                st["fehler_in_folge"] = st.get("fehler_in_folge", 0) + 1
            with open(FEHLERLOG, "a", encoding="utf-8") as f:
                f.write(f"\n--- {dt.datetime.now():%Y-%m-%d %H:%M} ({aufgabe}) ---\n{traceback.format_exc()}")
            alarm(e, f"FEHLER: {x} (Details in fehler.log)")
        if aufgabe in ("handel", "waechter") and e.get("dauer_arena") and e.get("modus") in ("papier", "testnetz"):
            dauer_arena_lauf(st, e)
        if aufgabe == "handel" and st.get("fehler_in_folge", 0) >= e["max_fehler_in_folge"]:
            abschalten(e, f"{st['fehler_in_folge']} Fehler in Folge.", st)
        speichere_json(ZUSTAND, st)
    finally:
        os.remove(SPERRE)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "handel")
