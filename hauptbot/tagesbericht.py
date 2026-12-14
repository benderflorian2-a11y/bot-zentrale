"""Tagesbericht fuer das Handy (Telegram): wie schlaegt sich der Bot in der Testphase, was hat er gelernt?
Nur Anzeige - aendert nichts. Daten: konto_verlauf.csv, trades.csv, entscheidungen.csv, zustand.json."""
import risiko

def nachrichten_zeile(ordner):
    """Letzte Nachrichtenlage (nachrichten_lage.jsonl) als kurze Zeile - leer, wenn das System aus ist."""
    import os, json
    p = os.path.join(ordner, "nachrichten_lage.jsonl")
    if not os.path.exists(p):
        return ""
    with open(p, encoding="utf-8") as f:
        zeilen = f.read().splitlines()
    if not zeilen:
        return ""
    l = json.loads(zeilen[-1])
    ok = l.get("quellen_ok") or {}
    z = (f"Nachrichten: {'keine Kaufsperre' if l.get('kauf_erlaubt') else 'KAUFSPERRE: ' + ' | '.join(l.get('gruende', []))[:150]}"
         f" | Quellen ok {sum(1 for v in ok.values() if v)}/{len(ok)}")
    wichtig = [e for e in l.get("ereignisse", []) if e.get("staerke") in ("hoch", "mittel")][:2]
    for e in wichtig:
        z += f"\n  - {e['titel'][:90]} ({'neg' if e.get('richtung') == -1 else 'pos' if e.get('richtung') == 1 else 'unklar'}, {e.get('status')})"
    return z

def text(st, verlauf, trades, entscheidungen, coin="BTC", version="v5", ziel_tage=30, ordner=None):
    if not verlauf or "buch" not in st:
        return "Tagesbericht: noch kein Handelslauf."
    start = float(st["buch"]["start"])
    heute = float(verlauf[-1]["konto_usdt"])
    gestern = float(verlauf[-2]["konto_usdt"]) if len(verlauf) > 1 else start
    preise = [float(x["preis"]) for x in entscheidungen if x.get("preis")]
    tage = risiko.papier_tage(st, version)
    z = [f"TAGESBERICHT {verlauf[-1]['datum']}  (Testphase Tag {tage} von mind. {ziel_tage})",
         f"Bot-Kapital: {heute:.2f} USDT | heute {heute - gestern:+.2f} | seit Start {heute - start:+.2f} "
         f"({heute / start - 1:+.2%})"]
    if len(preise) >= 2:
        z.append(f"Zum Vergleich {coin} selbst seit Start: {preise[-1] / preise[0] - 1:+.2%}")
    pos = st["buch"].get("coin", 0)
    z.append(f"Position: {pos:.6f} {coin}" + (" (investiert)" if pos > 0 else " (nicht investiert)"))
    if entscheidungen:
        letzte = entscheidungen[-1]
        z.append(f"Heute: {letzte['aktion']} - {letzte['begruendung'][:160]}")
    kaeufe = sum(1 for t in trades if t["seite"] == "BUY")
    verk = sum(1 for t in trades if t["seite"] == "SELL")
    gebuehren = sum(float(t["gebuehr_usdt"] or 0) for t in trades)
    z.append(f"Trades bisher: {kaeufe} Kaeufe, {verk} Verkaeufe, Gebuehren {gebuehren:.2f} USDT")
    gruende = {}
    for x in entscheidungen:
        if x["aktion"] == "NO TRADE":
            g = x["begruendung"].split(" | ")[0][:60]
            gruende[g] = gruende.get(g, 0) + 1
    if gruende:
        top = sorted(gruende.items(), key=lambda a: -a[1])[:3]
        z.append("Erfahrungen - warum meist nicht gehandelt: " + "; ".join(f"{n}x {g}" for g, n in top))
    try:
        import hebel_schatten
        h = hebel_schatten.text(st, start)
        if h:
            z.append(h)
        import mehrcoin_schatten
        mc = mehrcoin_schatten.text(st, start)
        if mc:
            z.append(mc)
        import nebenkonto, arena
        import dauer_arena
        for zeile in (nebenkonto.text(st), arena.text(st), dauer_arena.text(st) if st.get("dauer_arena") else None):
            if zeile:
                z.append(zeile)
        if ordner:
            import os, fehlerbuch
            l = fehlerbuch.Fehlerbuch(os.path.join(ordner, "fehlerbuch.jsonl")).lehren(n=2)
            if l:
                z.append("Lehren aus dem Fehlerbuch: " + "; ".join(l))
    except Exception:
        pass
    if ordner:
        try:
            n = nachrichten_zeile(ordner)
            if n:
                z.append(n)
        except Exception:
            pass
    hoch = max([start] + [float(v["konto_usdt"]) for v in verlauf])
    z.append(f"Groesstes Minus vom Hoechststand: {min(0.0, heute / hoch - 1):+.2%}")
    if tage < ziel_tage:
        z.append(f"Noch {ziel_tage - tage} Testtage bis zur ersten moeglichen Pruefung fuer Echtgeld.")
    return "\n".join(z)

def verlauf_text(verlauf, n=14):
    zeilen = [f"{v['datum']}: {float(v['konto_usdt']):.2f} USDT ({float(v['anteil_coin']):.0%} investiert)"
              for v in verlauf[-n:]]
    return "VERLAUF (letzte Tage)\n" + "\n".join(zeilen) if zeilen else "Noch kein Verlauf."
