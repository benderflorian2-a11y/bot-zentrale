"""
Echtgeld-Freigabe - Pruefkette. Ohne GUELTIGE Freigabe handelt der Bot IMMER nur mit Spielgeld.

Ablauf (Befehle in der Eingabeaufforderung im Bot-Ordner):
  1. python freigabe.py pruefen     -> statistische Pruefung + Walk-forward fuer Coin und Strategie,
                                       Ergebnis in pruefergebnisse.json (mit Pruefsumme der Strategie-Datei)
  2. python freigabe.py bericht     -> Papierbericht (papier_bericht.txt) aus mind. 30 Papiertagen
  3. python freigabe.py freigeben   -> zeigt alles an; nur wer den Bericht gelesen hat und den Satz
                                       ICH GEBE ECHTGELD FREI tippt, erzeugt FREIGABE.json
  4. python freigabe.py status      -> zeigt, was fehlt
  5. python freigabe.py widerrufen  -> loescht die Freigabe (sofort wieder Papier)

Eine Freigabe wird automatisch UNGUELTIG, wenn sich Strategie-Datei, Coin, Strategie-Version oder
eine Risiko-Einstellung aendert, wenn sie aelter als 180 Tage ist oder wenn ein Sicherheitsproblem
offen ist (Dateien STOP oder KONTO_PRUEFEN, fehlender Stop-Schutz).
"""
import sys, os, json, hashlib, datetime as dt

PRUEF, FREI, PBERICHT = "pruefergebnisse.json", "FREIGABE.json", "papier_bericht.txt"
MAX_ALTER_TAGE = 180
RISIKO_SCHLUESSEL = ("coin", "strategie_version", "zugewiesenes_kapital_usdt", "risiko_pro_trade_prozent",
                     "gap_reserve_prozent", "tagesverlust_limit_prozent", "max_offenes_risiko_prozent",
                     "notbremse_prozent", "max_order_usdt", "bei_fehlendem_stop_verkaufen",
                     "cash_puffer_prozent", "max_position_prozent", "max_kaeufe_pro_tag")
SATZ = "ICH GEBE ECHTGELD FREI"

def _hash_datei(pfad):
    with open(pfad, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()

def code_hash(ordner, version):
    return _hash_datei(os.path.join(ordner, "strategien", f"{version}.py"))

def einstellungs_hash(e):
    return hashlib.sha256(json.dumps({k: e.get(k) for k in RISIKO_SCHLUESSEL}, sort_keys=True).encode()).hexdigest()

def _lies(pfad):
    if not os.path.exists(pfad):
        return None
    with open(pfad, encoding="utf-8") as f:
        return json.load(f)

def _alter_tage(iso):
    return (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(iso)).days

def offene_pruefungen(e, st, ordner):
    """Alle Gruende, warum KEIN Echtgeld erlaubt ist. Leere Liste = Freigabe gueltig."""
    g = []
    v, coin = e["strategie_version"], e["coin"]
    ch = code_hash(ordner, v)
    # 1. statistische Validierung + Walk-forward
    p = (_lies(os.path.join(ordner, PRUEF)) or {}).get(f"{v}/{coin}")
    if not p:
        g.append("keine Pruefergebnisse (python freigabe.py pruefen)")
    else:
        if p["code_hash"] != ch:
            g.append("Strategie-Datei seit der Pruefung veraendert")
        if not p["statistik_bestanden"]:
            g.append("statistische Validierung nicht bestanden")
        if not p["walk_forward_bestanden"]:
            g.append("Walk-forward-Test (Out-of-sample) nicht bestanden")
        if _alter_tage(p["zeit"]) > MAX_ALTER_TAGE:
            g.append("Pruefergebnisse aelter als 180 Tage")
    # 2. Papierbetrieb
    tage = len(st.get("papier_tage", {}).get(v, []))
    if tage < 30:
        g.append(f"erst {tage} von 30 Papiertagen")
    # 3. ausdrueckliche Freigabe
    f = _lies(os.path.join(ordner, FREI))
    if not f:
        g.append("keine ausdrueckliche Freigabe (python freigabe.py freigeben)")
    else:
        if f.get("version") != v or f.get("coin") != coin:
            g.append("Freigabe gilt fuer eine andere Strategie oder einen anderen Coin")
        if f.get("code_hash") != ch:
            g.append("Strategie-Datei seit der Freigabe veraendert")
        if f.get("einstellungs_hash") != einstellungs_hash(e):
            g.append("Risiko-Einstellungen seit der Freigabe veraendert")
        if _alter_tage(f["zeit"]) > MAX_ALTER_TAGE:
            g.append("Freigabe aelter als 180 Tage")
        pb = os.path.join(ordner, PBERICHT)
        if not os.path.exists(pb) or f.get("papierbericht_hash") != _hash_datei(pb):
            g.append("Papierbericht fehlt oder wurde nach der Freigabe veraendert")
    # 4. offene Sicherheitsprobleme
    for datei, text in (("STOP", "Not-Aus aktiv"), ("KONTO_PRUEFEN", "Kontopruefung offen")):
        if os.path.exists(os.path.join(ordner, datei)):
            g.append(text)
    if st.get("schutz_fehlt"):
        g.append("Stop-Schutz fehlte zuletzt (kritischer Fehler)")
    return g

def pruefen(e, st, ordner):
    g = offene_pruefungen(e, st, ordner)
    return not g, g

# ---------- Befehle ----------
def _laden(ordner):
    e = _lies(os.path.join(ordner, "einstellungen.json"))
    if not e:
        sys.exit("einstellungen.json fehlt - erst einmal 'python trend_bot.py' ausfuehren.")
    st = _lies(os.path.join(ordner, "zustand.json")) or {}
    return e, st

def befehl_pruefen(ordner):
    import validierung
    e, _ = _laden(ordner)
    v, coin = e["strategie_version"], e["coin"]
    s = validierung.pruefe_coin(v, coin)
    wf = validierung.walk_forward(v, coin)
    print(validierung.text_pruefung(s)); print(); print(validierung.text_walk_forward(wf))
    alle = _lies(os.path.join(ordner, PRUEF)) or {}
    alle[f"{v}/{coin}"] = {"zeit": dt.datetime.now(dt.timezone.utc).isoformat(), "code_hash": code_hash(ordner, v),
                          "statistik_bestanden": s["bestanden"], "walk_forward_bestanden": wf["bestanden"],
                          "erwartung_90": s["erwartung_90"], "oos_gesamt": wf["oos_gesamt"],
                          "oos_profit_factor": wf["oos_profit_factor"]}
    with open(os.path.join(ordner, PRUEF), "w", encoding="utf-8") as f:
        json.dump(alle, f, indent=2)
    print(f"\nGespeichert in {PRUEF}.")

def papierbericht_text(ordner, e, st):
    import journal
    from kennzahlen import kennzahlen, text
    v = e["strategie_version"]
    verlauf = [x for x in journal.lies(os.path.join(ordner, "konto_verlauf.csv")) if x.get("version") == v]
    trades = [x for x in journal.lies(os.path.join(ordner, "trades.csv")) if x.get("version") == v and x["modus"] == "papier"]
    ents = [x for x in journal.lies(os.path.join(ordner, "entscheidungen.csv")) if x.get("version") == v]
    log = open(os.path.join(ordner, "protokoll.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(ordner, "protokoll.txt")) else ""
    z = [f"PAPIERBERICHT - Strategie {v}, Coin {e['coin']}, erstellt {dt.datetime.now():%d.%m.%Y %H:%M}",
         f"Papiertage: {len(st.get('papier_tage', {}).get(v, []))}",
         f"Entscheidungen protokolliert: {len(ents)}  (davon NO TRADE: {sum(1 for x in ents if x['aktion'] == 'NO TRADE')})",
         f"Papier-Trades: {len(trades)}  | Gebuehren gesamt: {sum(float(x['gebuehr_usdt']) for x in trades):.2f} USDT",
         f"Kritische Meldungen im Protokoll: {log.count('KRITISCH')}  | Fehler: {log.count('FEHLER:')}  "
         f"| Konto gesperrt: {log.count('NEUE ORDERS GESPERRT')}"]
    if len(verlauf) >= 2:
        z.append(text("Kennzahlen Papierbetrieb", kennzahlen([float(x["konto_usdt"]) for x in verlauf],
                                                           [float(x["anteil_coin"]) for x in verlauf],
                                                           sum(float(x["gebuehr_usdt"]) for x in trades))))
    z.append("\nTrades:")
    z += [f"  {x['zeit']} {x['seite']} {float(x['menge']):.8f} zu {float(x['preis_ausgefuehrt']):,.2f} - {x['grund']}" for x in trades]
    return "\n".join(z) + "\n"

def befehl_bericht(ordner):
    e, st = _laden(ordner)
    t = papierbericht_text(ordner, e, st)
    with open(os.path.join(ordner, PBERICHT), "w", encoding="utf-8") as f:
        f.write(t)
    print(t); print(f"Gespeichert in {PBERICHT}. Bitte vollstaendig lesen, bevor du freigibst.")

def befehl_freigeben(ordner, eingabe=input):
    e, st = _laden(ordner)
    ohne_freigabe = [g for g in offene_pruefungen(e, st, ordner)
                     if not g.startswith(("keine ausdrueckliche Freigabe", "Freigabe ", "Papierbericht fehlt",
                                          "Risiko-Einstellungen seit der Freigabe", "Strategie-Datei seit der Freigabe"))]
    if not os.path.exists(os.path.join(ordner, PBERICHT)):
        ohne_freigabe.append("Papierbericht fehlt (python freigabe.py bericht)")
    if ohne_freigabe:
        print("FREIGABE NICHT MOEGLICH:"); [print("  - " + g) for g in ohne_freigabe]
        return False
    p = (_lies(os.path.join(ordner, PRUEF)) or {})[f"{e['strategie_version']}/{e['coin']}"]
    print(open(os.path.join(ordner, PBERICHT), encoding="utf-8").read())
    print(f"Strategie {e['strategie_version']} auf {e['coin']}: Statistik bestanden, Walk-forward bestanden "
          f"(Testjahre {p['oos_gesamt']:+.0%}, Profit Factor {p['oos_profit_factor']:.2f}).")
    print(f"Bot-Kapital {e['zugewiesenes_kapital_usdt']} USDT, Risiko je Trade {e['risiko_pro_trade_prozent']} %, "
          f"Notbremse {e['notbremse_prozent']} %.\nVergangene Ergebnisse garantieren keine kuenftigen.")
    name = eingabe("Dein Name: ").strip()
    satz = eingabe(f"Zur Freigabe genau tippen: {SATZ}\n> ").strip()
    if not name or satz != SATZ:
        print("Nicht freigegeben."); return False
    f = {"zeit": dt.datetime.now(dt.timezone.utc).isoformat(), "name": name, "version": e["strategie_version"],
         "coin": e["coin"], "code_hash": code_hash(ordner, e["strategie_version"]), "einstellungs_hash": einstellungs_hash(e),
         "papierbericht_hash": _hash_datei(os.path.join(ordner, PBERICHT)), "pruefung": p}
    with open(os.path.join(ordner, FREI), "w", encoding="utf-8") as datei:
        json.dump(f, datei, indent=2)
    print(f"Freigegeben und gespeichert in {FREI}. Echtgeld erst, wenn 'modus' auf 'echt' steht."); return True

def befehl_status(ordner):
    e, st = _laden(ordner)
    g = offene_pruefungen(e, st, ordner)
    print("ECHTGELD ERLAUBT" if not g else "ECHTGELD GESPERRT:\n  - " + "\n  - ".join(g))

if __name__ == "__main__":
    ordner = os.path.dirname(os.path.abspath(__file__))
    befehl = sys.argv[1] if len(sys.argv) > 1 else "status"
    if befehl == "widerrufen":
        if os.path.exists(os.path.join(ordner, FREI)):
            os.remove(os.path.join(ordner, FREI))
        print("Freigabe widerrufen - der Bot handelt wieder mit Spielgeld.")
    else:
        {"pruefen": befehl_pruefen, "bericht": befehl_bericht, "freigeben": befehl_freigeben,
         "status": befehl_status}[befehl](ordner)
