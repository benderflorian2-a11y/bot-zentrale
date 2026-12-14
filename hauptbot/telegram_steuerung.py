"""Steuerung des Bots vom Handy ueber Telegram.  Aufruf (laeuft dauerhaft):  python telegram_steuerung.py

Befehle (nur aus DEINEM Chat - telegram_chat_id in einstellungen.json; alle anderen werden ignoriert):
  /heute           Tagesbericht: Ergebnis, Vergleich mit BTC, Testtage, Erfahrungen
  /verlauf         Kontostand der letzten 14 Tage
  /status          Modus, Zustand, Position, letzte Meldungen
  /budget          Kapital, gebunden/frei, Risiko, Grenzen
  /bericht         Wochenbericht jetzt
  /pause           keine neuen Kaeufe (Verkaeufe und Stop-Loss laufen weiter)
  /weiter          Kaufpause aufheben
  /notaus JA       Not-Aus: Bot handelt gar nicht mehr (Stops bei Binance bleiben liegen)
  /start JA        Not-Aus aufheben
  /dauer           Dauer-Arena (stuendlich, 30 Coins, long+short, Hebel)
  /uebersicht      Uebersicht als Seite aufs Handy (alle Bots, Trades, Friedhof)
  /hilfe           diese Liste
Absichtlich NICHT moeglich: Echtgeld einschalten, Risiko erhoehen, Schluessel aendern, Orders senden.
Das geht nur am PC (Echtgeld zusaetzlich nur ueber freigabe.py).
"""
import json, os, sys, time
import requests

ORDNER = os.path.dirname(os.path.abspath(__file__))

HILFE = ("Befehle:\n/heute - Tagesbericht (wie laeuft die Testphase)\n/arena - Rangliste der Spielgeld-Bots\n/dauer - Dauer-Arena (stuendlich, Hebel, long+short)\n/uebersicht - Uebersicht als Seite (alle Bots, Trades, Friedhof)\n/lehren - Lehren aus dem Fehlerbuch\n/verlauf - Kontostand der letzten 14 Tage\n/status - Zustand und Position\n/budget - Kapital und Risiko\n/bericht - Wochenbericht\n"
         "/pause - keine neuen Kaeufe\n/weiter - Kaufpause aufheben\n/notaus JA - Bot komplett anhalten\n"
         "/start JA - Not-Aus aufheben\n(Echtgeld kann vom Handy aus NICHT eingeschaltet werden.)")

def _einst():
    import trend_bot
    return trend_bot.lade_json(trend_bot.EINST, trend_bot.STANDARD)

def _zustand():
    import trend_bot as t
    p = t.ZUSTAND
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)

def _letzte_zeilen(p, n=4):
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8", errors="replace") as f:
        return [z.rstrip() for z in f.readlines()[-n:]]

def status_text():
    import trend_bot as t
    e, st = _einst(), _zustand()
    zustand = ("NOT-AUS" if os.path.exists(t.STOPDATEI) else "KONTO GESPERRT (am PC pruefen)" if os.path.exists(t.KONTODATEI)
               else "PAUSIERT (schlechte Leistung)" if os.path.exists(t.PAUSEDATEI)
               else "KAUFPAUSE (von Hand)" if os.path.exists(t.KAUFPAUSEDATEI) else "aktiv")
    buch = st.get("buch") or {}
    z = [f"Modus: {e.get('modus')} | Strategie {e.get('strategie_version')} | {e.get('coin')}",
         f"Zustand: {zustand}",
         f"Bot-Bestand: {buch.get('coin', 0):.8f} {e.get('coin')} | {buch.get('usdt', 0):.2f} USDT frei"
         if buch else "Noch kein Handelslauf.",
         "Letzte Meldungen:"] + _letzte_zeilen(t.LOG)
    return "\n".join(z)

def befehl(text, e):
    """Fuehrt einen Befehl aus und gibt die Antwort zurueck (reine Logik, testbar)."""
    import trend_bot as t
    teile = (text or "").strip().split()
    if not teile:
        return None
    b = teile[0].lower().split("@")[0]
    ja = len(teile) > 1 and teile[1].upper() == "JA"
    if b in ("/hilfe", "/help", "/start") and not (b == "/start" and ja):
        return HILFE
    if b == "/status":
        return status_text()
    if b in ("/heute", "/tagesbericht"):
        import tagesbericht, journal
        return tagesbericht.text(_zustand(), journal.lies(t.VERLAUF), journal.lies(t.TRADES),
                                 journal.lies(t.ENTSCHEIDUNGEN), e.get("coin", "BTC"), e.get("strategie_version", "v5"),
                                 ordner=t.ORDNER)
    if b == "/arena":
        import arena, fehlerbuch
        return arena.text(_zustand(), fehlerbuch.Fehlerbuch(os.path.join(t.ORDNER, "fehlerbuch.jsonl")), kurz=False) \
            or "Arena laeuft ab dem naechsten Handelslauf."
    if b == "/dauer":
        import dauer_arena, fehlerbuch
        st = _zustand()
        l = fehlerbuch.Fehlerbuch(os.path.join(t.ORDNER, "dauer_fehlerbuch.jsonl")).lehren(n=3)
        return dauer_arena.text(st, kurz=False) + ("\nHaeufigste Fehler: " + "; ".join(l) if l else "")
    if b == "/uebersicht":
        import uebersicht
        return {"datei": uebersicht.erstellen(_zustand(), t.ORDNER),
                "text": "Bot-Uebersicht - Datei antippen, oeffnet im Browser."}
    if b == "/lehren":
        import fehlerbuch
        l = fehlerbuch.Fehlerbuch(os.path.join(t.ORDNER, "fehlerbuch.jsonl")).lehren(n=5)
        return "LEHREN (haeufigste Fehler):\n" + "\n".join(l) if l else "Noch keine abgeschlossenen Trades im Fehlerbuch."
    if b == "/verlauf":
        import tagesbericht, journal
        return tagesbericht.verlauf_text(journal.lies(t.VERLAUF))
    if b == "/budget":
        return t.budget_text(e, _zustand())
    if b == "/bericht":
        t.main("bericht")
        return "\n".join(_letzte_zeilen(t.BERICHT, 30)) or "Noch kein Bericht."
    if b == "/pause":
        with open(t.KAUFPAUSEDATEI, "w", encoding="utf-8") as f:
            f.write(f"Kaufpause per Telegram {time.strftime('%Y-%m-%d %H:%M')}\n")
        t.log("Telegram: Kaufpause gesetzt.")
        return "Kaufpause AN: keine neuen Kaeufe. Verkaeufe und Stop-Loss laufen weiter. Aufheben mit /weiter"
    if b == "/weiter":
        if os.path.exists(t.KAUFPAUSEDATEI):
            os.remove(t.KAUFPAUSEDATEI)
        t.log("Telegram: Kaufpause aufgehoben.")
        return "Kaufpause AUS."
    if b == "/notaus":
        if not ja:
            return "Wirklich Not-Aus? Dann sende: /notaus JA"
        with open(t.STOPDATEI, "w", encoding="utf-8") as f:
            f.write(f"Not-Aus per Telegram {time.strftime('%Y-%m-%d %H:%M')}\n")
        t.log("Telegram: NOT-AUS gesetzt.")
        return ("NOT-AUS aktiv: der Bot handelt nicht mehr. Ein Stop-Loss, der schon bei Binance liegt, bleibt dort "
                "bestehen (in der Binance-App sichtbar). Aufheben mit /start JA")
    if b == "/start" and ja:
        if os.path.exists(t.STOPDATEI):
            os.remove(t.STOPDATEI)
        t.log("Telegram: Not-Aus aufgehoben.")
        return "Not-Aus aufgehoben. Der Bot laeuft beim naechsten geplanten Lauf wieder."
    return "Unbekannter Befehl. /hilfe zeigt alle Befehle."

def verarbeiten(update, chat, e):
    """Eine Telegram-Nachricht: nur aus dem eigenen Chat wird etwas ausgefuehrt."""
    m = update.get("message") or {}
    if str((m.get("chat") or {}).get("id")) != str(chat):
        return None                                    # fremde Chats: keine Antwort, keine Aktion
    try:
        return befehl(m.get("text", ""), e)
    except Exception as x:
        return f"Fehler: {x}"

def schleife():
    e = _einst()
    token, chat = e.get("telegram_token"), str(e.get("telegram_chat_id") or "")
    if not token or not chat:
        print("telegram_token und telegram_chat_id fehlen in einstellungen.json - siehe START_HIER.txt.")
        return
    url = f"https://api.telegram.org/bot{token}"
    versatz = None
    print("Telegram-Steuerung laeuft. Beenden mit Strg+C.")
    while True:
        try:
            r = requests.get(f"{url}/getUpdates", params={"timeout": 50, "offset": versatz}, timeout=60).json()
            for u in r.get("result", []):
                versatz = u["update_id"] + 1
                antwort = verarbeiten(u, chat, _einst())
                if isinstance(antwort, dict):                 # Datei (z. B. uebersicht.html) als Dokument
                    with open(antwort["datei"], "rb") as f:
                        requests.post(f"{url}/sendDocument", data={"chat_id": chat, "caption": antwort["text"]},
                                      files={"document": (os.path.basename(antwort["datei"]), f, "text/html")}, timeout=60)
                elif antwort:
                    requests.post(f"{url}/sendMessage", data={"chat_id": chat, "text": antwort[:4000]}, timeout=15)
        except Exception as x:
            print(f"Verbindung unterbrochen ({type(x).__name__}) - neuer Versuch in 30 s")   # ohne Details: URL enthaelt den Token
            time.sleep(30)

if __name__ == "__main__":
    schleife()
