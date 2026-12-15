"""Welche Hauptbot-Aufgaben sind jetzt faellig? (Berliner Zeit) Gibt sie zeilenweise aus und merkt sie sich."""
import datetime as dt, json, os, sys
from zoneinfo import ZoneInfo

DATEI = os.path.join(os.path.dirname(__file__), "..", "hauptbot", "zeitplan_erledigt.json")

def faellig(jetzt, erledigt):
    tag, stunde = jetzt.strftime("%Y-%m-%d"), jetzt.strftime("%Y-%m-%d %H")
    auf = []
    if jetzt.hour >= 9 and erledigt.get("handel") != tag:
        auf.append(("handel", tag))
    if jetzt.weekday() == 6 and jetzt.hour >= 10 and erledigt.get("bericht") != tag:
        auf.append(("bericht", tag))
    if jetzt.minute >= 20 and erledigt.get("waechter") != stunde and not auf:
        auf.append(("waechter", stunde))
    return auf

if __name__ == "__main__":
    jetzt = dt.datetime.now(ZoneInfo("Europe/Berlin"))
    try:
        erledigt = json.load(open(DATEI))
    except Exception:
        erledigt = {}
    auf = faellig(jetzt, erledigt)
    for name, marke in auf:
        erledigt[name] = marke
        print(name)
    json.dump(erledigt, open(DATEI, "w"))
