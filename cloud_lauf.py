"""Dauer-Arena in der Cloud (GitHub Actions, stuendlich): 60 Spielgeld-Bots, sendet NIE Orders, braucht keine
Schluessel (nur oeffentliche Binance-Kurse). Zustand liegt in zustand.json im Repo; danach wird index.html
(die Live-Seite) neu geschrieben und alles zurueck ins Repo gespeichert."""
import json, os, datetime as dt
import dauer_arena, fehlerbuch, marktdaten as md, uebersicht

ORDNER = os.path.dirname(os.path.abspath(__file__))
P = lambda n: os.path.join(ORDNER, n)

def main():
    st = {}
    if os.path.exists(P("zustand.json")):
        with open(P("zustand.json"), encoding="utf-8") as f:
            st = json.load(f)
    vorher = (st.get("dauer_arena") or {}).get("laeufe", 0)
    fb = fehlerbuch.Fehlerbuch(P("dauer_fehlerbuch.jsonl"))
    a = dauer_arena.stundenlauf(st, md.hole, fb, friedhof_datei=P("dauer_friedhof.txt"))
    fb.speichern()
    if a["laeufe"] > vorher:
        uebersicht.verlauf_anhaengen(P("dauer_verlauf.csv"), a, a["stunde"])
    with open(P("zustand.json") + ".tmp", "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(P("zustand.json") + ".tmp", P("zustand.json"))
    uebersicht.erstellen(st, ORDNER, datei="index.html")
    fehler = sorted({x for b in a["bots"] for x in b.get("fehler", [])})
    print(f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC: Lauf {a['laeufe']}, "
          f"{sum(len(b['pos']) for b in a['bots'])} offene Positionen, {len(a.get('coins', []))} Coins, "
          f"letzte Kerze {a.get('letzte_kerze')}, Fehler: {fehler[:3] or 'keine'}")

if __name__ == "__main__":
    main()
