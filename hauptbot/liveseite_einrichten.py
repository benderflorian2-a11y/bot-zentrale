"""Einmalig: GitHub-Token aus der Zwischenablage in den Windows-Tresor legen und die Uebersicht hochladen.
Ablauf: Token auf GitHub kopieren, dann LIVESEITE_EINRICHTEN.bat doppelklicken. Das Token wird nicht angezeigt
und danach aus der Zwischenablage geloescht."""
import json
import keyring

def zwischenablage():
    import tkinter as tk
    r = tk.Tk(); r.withdraw()
    try:
        return (r.clipboard_get() or "").strip(), r
    except Exception:
        return "", r

tok, fenster = zwischenablage()
if not tok.startswith(("github_pat_", "ghp_")):
    print("In der Zwischenablage ist kein GitHub-Schluessel.")
    print("Bitte auf GitHub beim Schluessel auf das Kopieren-Symbol klicken und die Datei nochmal starten.")
else:
    keyring.set_password("trendbot-github", "token", tok)
    fenster.clipboard_clear(); fenster.update()             # Schluessel nicht in der Zwischenablage lassen
    print("Schluessel sicher im Windows-Tresor gespeichert (Zwischenablage geleert).")
    print("Lade die Uebersicht hoch ...")
    import uebersicht, veroeffentlichen, trend_bot as t
    e = t.lade_json(t.EINST, t.STANDARD)
    with open(t.ZUSTAND, encoding="utf-8") as f:
        st = json.load(f)
    try:
        link = veroeffentlichen.hochladen(uebersicht.erstellen(st, t.ORDNER), e["github_seite"], tok)
        print("\nFERTIG. Dein Link: " + link)
        print("Er ist in 1-2 Minuten erreichbar. Danach aktualisiert der PC die Seite jede Stunde.")
    except Exception as x:
        print(f"\nHochladen hat nicht geklappt: {x}")
fenster.destroy()
