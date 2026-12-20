"""Dauer-Arena in der Cloud (GitHub Actions, stuendlich): 60 Spielgeld-Bots, sendet NIE Orders, braucht keine
Schluessel (nur oeffentliche Binance-Kurse). Zustand liegt in zustand.json im Repo; danach wird index.html
(die Live-Seite) neu geschrieben und alles zurueck ins Repo gespeichert."""
import json, os, sys, datetime as dt
import dauer_arena, fehlerbuch, marktdaten as md, uebersicht

ORDNER = os.path.dirname(os.path.abspath(__file__))
HAUPTBOT = os.path.join(ORDNER, "hauptbot")

def hauptbot_text():
    """Tagesbericht des Bitcoin-Hauptbots (laeuft im Ordner hauptbot/, eigener Workflow) fuer die Live-Seite."""
    try:
        sys.path.append(HAUPTBOT)
        import trend_bot as t, journal, tagesbericht
        with open(t.ZUSTAND, encoding="utf-8") as f:
            st_h = json.load(f)
        return tagesbericht.text(st_h, journal.lies(t.VERLAUF), journal.lies(t.TRADES), journal.lies(t.ENTSCHEIDUNGEN),
                                 "BTC", "v5", ordner=t.ORDNER)
    except Exception as x:
        return f"Hauptbot: noch kein Bericht ({x})"
P = lambda n: os.path.join(ORDNER, n)

def nachrichtenlage(max_alter_h=3):
    """Neueste Nachrichtenlage, die der Hauptbot stuendlich aus dem Internet holt (RSS von Krypto-/Finanzseiten)."""
    try:
        with open(os.path.join(HAUPTBOT, "nachrichten_lage.jsonl"), encoding="utf-8") as f:
            zeilen = [z for z in f.read().splitlines() if z.strip()]
        lage = json.loads(zeilen[-1])
        alter = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(lage["zeit"])
        return lage if alter.total_seconds() < max_alter_h * 3600 else None
    except Exception:
        return None

def marktwissen():
    """Kostenlose Marktdaten: Fear & Greed Index (alternative.me) und Funding-Raten (OKX, oeffentlich).
    Fehlt etwas, laeuft alles ohne diese Daten weiter."""
    m = {}
    try:
        x = md.hole("https://api.alternative.me/fng/", {"limit": 1}, versuche=1)["data"][0]
        m["fng"], m["fng_text"] = int(x["value"]), x.get("value_classification")
    except Exception:
        pass
    fu = {}
    for k in ("BTC", "ETH"):
        try:
            fu[k] = float(md.hole("https://www.okx.com/api/v5/public/funding-rate", {"instId": f"{k}-USDT-SWAP"}, versuche=1)["data"][0]["fundingRate"])
        except Exception:
            pass
    if fu:
        m["funding"] = fu
    return m

def main():
    st = {}
    if os.path.exists(P("zustand.json")):
        with open(P("zustand.json"), encoding="utf-8") as f:
            st = json.load(f)
    vorher = (st.get("dauer_arena") or {}).get("laeufe", 0)
    fb = fehlerbuch.Fehlerbuch(P("dauer_fehlerbuch.jsonl"))
    a = dauer_arena.stundenlauf(st, md.hole, fb, friedhof_datei=P("dauer_friedhof.txt"), nachrichten=nachrichtenlage(), markt=marktwissen())
    fb.speichern()
    if a["laeufe"] > vorher:
        uebersicht.verlauf_anhaengen(P("dauer_verlauf.csv"), a, a["stunde"])
    with open(P("zustand.json") + ".tmp", "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(P("zustand.json") + ".tmp", P("zustand.json"))
    uebersicht.erstellen(st, ORDNER, datei="index.html", extra_texte=[hauptbot_text()])
    try:
        import strategiebuch
        strategiebuch.erstellen(st, ORDNER)
    except Exception as x:
        print("Strategie-Buch nicht geschrieben:", x)
    fehler = sorted({x for b in a["bots"] for x in b.get("fehler", [])})
    print(f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC: Lauf {a['laeufe']}, "
          f"{sum(len(b['pos']) for b in a['bots'])} offene Positionen, {len(a.get('coins', []))} Coins, "
          f"letzte Kerze {a.get('letzte_kerze')}, Fehler: {fehler[:3] or 'keine'}")

if __name__ == "__main__":
    main()
