"""Uebersicht als HTML-Seite (uebersicht.html im Bot-Ordner, jede Stunde neu; per Telegram /uebersicht aufs Handy).
Zeigt: wer gerade was handelt (mit LIVE-Kursen von Binance, alle 15 s), alle Bots mit Namen und Plus/Minus,
Verlauf, letzte Trades, Friedhof, gemeinsame Sperren. Die Bots selbst entscheiden weiter einmal pro Stunde.
Liest nur - aendert nichts, sendet nie Orders."""
import csv, html, json, os, datetime as dt

def verlauf_anhaengen(datei, a, stunde):
    neu = not os.path.exists(datei)
    with open(datei, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        if neu:
            w.writerow(["zeit", "gesamt", "bester", "anzahl"])
        werte = [b["wert"] for b in a["bots"]]
        w.writerow([stunde, round(sum(werte), 2), round(max(werte), 2), len(werte)])

def _verlauf(datei, n=24 * 30):
    if not os.path.exists(datei):
        return []
    with open(datei, encoding="utf-8") as f:
        z = list(csv.DictReader(f, delimiter=";"))
    if not z:
        return []
    i = len(z) - 1                                  # nur das aktuelle Bot-Feld (gleiche Anzahl Bots)
    while i > 0 and z[i - 1]["anzahl"] == z[-1]["anzahl"]:
        i -= 1
    return z[i:][-n:]

def _vergleich(bots, schluessel, titel):
    gruppen = {}
    for b in bots:
        gruppen.setdefault(schluessel(b), []).append(b)
    zeilen = []
    for k, g in sorted(gruppen.items(), key=lambda kv: -sum(b["wert"] / b["start"] for b in kv[1]) / len(kv[1])):
        tr = [t for b in g for t in b["trades"]]
        schnitt = sum(b["wert"] / b["start"] - 1 for b in g) / len(g)
        quote = f"{sum(1 for t in tr if t['ergebnis'] > 0) / len(tr):.0%}" if tr else "-"
        zeilen.append(f"<tr><td>{html.escape(str(k))}</td><td class='r'>{len(g)}</td><td class='r'>{_pz(schnitt)}</td>"
                      f"<td class='r'>{sum(b['anzahl_trades'] for b in g)}</td><td class='r'>{quote}</td></tr>")
    return (f"<table class='tab'><tr><th>{titel}</th><th class='r'>Bots</th><th class='r'>&Oslash; Ergebnis</th>"
            f"<th class='r'>Trades</th><th class='r'>Treffer</th></tr>{''.join(zeilen)}</table>")

def _trades(datei, n=30):
    if not os.path.exists(datei):
        return []
    with open(datei, encoding="utf-8") as f:
        zeilen = f.readlines()[-n:]
    return [json.loads(z) for z in reversed(zeilen) if z.strip()]

def _zahl(x, nk=0):
    return f"{x:,.{nk}f}".replace(",", "X").replace(".", ",").replace("X", ".")

def _pz(x):
    return f"<span class='{'plus' if x >= 0 else 'minus'}'>{'+' if x >= 0 else ''}{_zahl(x * 100, 1)} %</span>"

def _kurve(punkte, breite=640, hoehe=150):
    if len(punkte) < 2:
        return "<p class='leise'>Die Kurve erscheint nach ein paar Stunden.</p>"
    g = [float(p["gesamt"]) for p in punkte]
    start = float(punkte[0]["anzahl"]) * 1000
    lo, hi = min(g + [start]), max(g + [start])
    hi = hi if hi > lo else lo + 1
    xy = lambda i, v: (i * breite / (len(g) - 1), hoehe - 8 - (v - lo) / (hi - lo) * (hoehe - 16))
    linie = " ".join(f"{x:.1f},{y:.1f}" for x, y in (xy(i, v) for i, v in enumerate(g)))
    farbe = "#3ddc84" if g[-1] >= start else "#ff6b6b"
    return (f"<svg viewBox='0 0 {breite} {hoehe}' class='kurve'><line x1='0' x2='{breite}' y1='{xy(0, start)[1]:.1f}' "
            f"y2='{xy(0, start)[1]:.1f}' class='null'/><polyline points='{linie}' fill='none' stroke='{farbe}' "
            f"stroke-width='2.5'/></svg><p class='leise'>Alle Bots zusammen &middot; gestrichelt = Startkapital</p>")

def _kurz_bot(name):
    return name.split(" (")[0]

PHASEN = (("auf", "steigend"), ("ab", "fallend"), ("seit", "seitwaerts"))

def _zeugnis_zeile(z, schl):
    e = (z or {}).get("kombis", {}).get(schl)
    if not e:
        return ""
    teile = []
    for k, name in PHASEN:
        x = e.get(k) or {}
        if not x.get("trades"):
            continue
        pf = x.get("pf") or 0
        farbe = "plus" if pf >= 1.0 else "minus"
        teile.append(f"{name} <span class='{farbe}'>{_zahl(min(pf, 9.9), 2)}</span>")
    return "<div class='leise'>Geschichte (Profit Factor): " + " &middot; ".join(teile) + "</div>" if teile else ""

def _geschichte(z):
    if not z:
        return "<p class='leise'>Noch kein Geschichts-Zeugnis vorhanden.</p>"
    teile = []
    for k, name in PHASEN:
        top = sorted(((e[k]["pf"] or 0, e[k]["trades"], s) for s, e in z["kombis"].items()
                      if e.get(k) and e[k]["trades"] >= 30), reverse=True)[:3]
        zeilen = "".join(f"<li>{html.escape(s.replace('|', ' · '))} <span class='plus'>PF {_zahl(pf, 2)}</span> "
                         f"<span class='leise'>({n} Trades)</span></li>" for pf, n, s in top)
        teile.append(f"<p><b>Markt {name}:</b></p><ul class='liste'>{zeilen}</ul>")
    return (f"<p class='leise'>{html.escape(z.get('stand', ''))}. Profit Factor = Gewinne geteilt durch Verluste "
            f"(ueber 1 = Plus). Die Bots steigen in einer Phase nicht ein, in der ihre Regel frueher mit mind. 30 Trades "
            f"verloren hat.</p>" + "".join(teile))

KATEGORIEN = [("team", "Team-Bot", "Lernt aus jedem Trade aller Bots und handelt nur, was sich bewaehrt - soll spaeter Echtgeld traden"),
              ("labor", "Labor-Rezepte", "Im Strategie-Labor gemeinsam entwickelt, 2018-26 geprueft"),
              ("meme", "Meme-Coin-Bots", "Handeln nur Meme-Coins (DOGE, PEPE, SHIB, BONK ...)"),
              ("vollgas", "Vollgas (100 % Risiko)", "Gegenprobe: alles auf eine Karte"),
              ("spieler", "Spieler (10x Hebel)", "Hoher Hebel, Gewinne werden ab +4R gesichert"),
              ("tag", "Tagesbots", "Entscheiden einmal am Tag (Tageskerzen)"),
              ("scalper", "Scalper (Stundenkerzen)", "Experiment: kurz rein, kurz raus"),
              ("studie", "Studien-Bots (4 Std.)", "Jede Strategie in jede Richtung mit 3 Ausstiegen")]

def kategorie(b):
    if b.get("team"):
        return "team"
    if b.get("gruppe") == "Meme":
        return "meme"
    if b.get("rezept"):
        return "labor"
    if b.get("gruppe") == "Vollgas":
        return "vollgas"
    if b.get("kerze") == "1h":
        return "scalper"
    if b.get("kerze") == "1d":
        return "tag"
    if b["hebel"] >= 10:
        return "spieler"
    return "studie"

def _art(b):
    if b.get("gruppe") == "Vollgas":
        return "VOLLGAS (100 % Risiko, 10x)"
    kz = {"1d": "Tageskerzen", "1h": "Scalper (Stundenkerzen)"}.get(b.get("kerze"), "4-Std.")
    if b.get("rezept"):
        f = b.get("filter")
        return ("LABOR-Rezept, " + kz + (f" + Filter {f['klasse']}" if f else "")
                + (" - nur Phase " + "/".join(b["phasen"]) if b.get("phasen") else ""))
    return kz

def erstellen(st, ordner, datei="uebersicht.html", extra_texte=()):
    import dauer_arena as d, historie
    zeugnis = historie.laden(d.ZEUGNIS_DATEI)
    e = html.escape
    a = st.get("dauer_arena") or {"bots": [], "friedhof": [], "coins": [], "laeufe": 0}
    bots = sorted(a["bots"], key=lambda b: (not b.get("team"), -b["wert"]))
    start = sum(b["start"] for b in bots) or 1
    gesamt = sum(b["wert"] for b in bots)
    alle_tr = [t for b in bots for t in b["trades"]]
    gew = sum(1 for t in alle_tr if t["ergebnis"] > 0)

    # Daten fuer die Live-Rechnung im Browser
    daten = []
    for i, b in enumerate(bots):
        daten.append({"id": i, "geld": b["geld"], "start": b["start"],
                      "pos": [{"coin": c, "seite": p["seite"], "hebel": p["hebel"], "einsatz": p["einsatz"],
                               "einstieg": p["einstieg"], "letzter": p["letzter"]} for c, p in b["pos"].items()]})

    top = max(bots, key=lambda b: (b["wert"] / b["start"], not b.get("team"))) if bots else None
    karten = (f"<div class='karte'><div class='leise'>Alle Bots zusammen</div><div class='gross' id='gesamt'>{_zahl(gesamt)}</div>"
              f"<div id='gesamt_pz'>{_pz(gesamt / start - 1)}</div></div>"
              f"<div class='karte'><div class='leise'>Bester Bot</div><div class='gross'>{e(top.get('spitzname', '-')) if top else '-'}</div>"
              f"<div>{_zahl(top['wert']) if top else ''} {_pz(top['wert'] / top['start'] - 1) if top else ''}</div></div>"
              f"<div class='karte'><div class='leise'>Trades</div><div class='gross'>{sum(b['anzahl_trades'] for b in bots)}</div>"
              f"<div class='leise'>{f'{gew / len(alle_tr):.0%} Gewinner' if alle_tr else 'noch keine fertig'}</div></div>"
              f"<div class='karte'><div class='leise'>Gestorben</div><div class='gross'>{len(a['friedhof'])}</div>"
              f"<div class='leise'>Generation {a.get('generation', 1)}</div></div>")

    # Gerade am Traden
    offen = []
    for i, b in enumerate(bots):
        for j, (c, p) in enumerate(b["pos"].items()):
            r = d.wert_pos(p, p["letzter"]) / p["einsatz"] - 1
            seite = "LONG" if p["seite"] == "long" else "SHORT"
            offen.append(f"<div class='zeile'><div><b>{e(b.get('spitzname', '?'))}</b> <span class='tag {p['seite']}'>"
                         f"{seite} {p['hebel']}x</span> <b>{e(c.replace('USDT', ''))}</b><div class='leise'>Einsatz "
                         f"{_zahl(p['einsatz'])} &middot; Einstieg {p['einstieg']:.6g} &middot; Stop {p['stop']:.6g} "
                         f"&middot; seit {p['stunden']} Std.</div></div><div class='r'><div id='d{i}_{j}'>{_pz(r)}</div>"
                         f"<div class='leise' id='k{i}_{j}'>Kurs {p['letzter']:.6g}</div></div></div>")
    offen_html = "".join(offen) or "<p class='leise'>Gerade keine offene Position.</p>"

    # Bot-Karten
    bk = []
    for i, b in enumerate(bots):
        tr = b["trades"]
        quote = f"{sum(1 for t in tr if t['ergebnis'] > 0) / len(tr):.0%} Treffer" if tr else "noch kein Trade fertig"
        ziel = min(1.0, b["wert"] / d.ZIEL)
        erbe = f" &middot; Erbe von {e(b['erbe_von'])}" if b.get("erbe_von") else ""
        chips = "".join(f"<span class='chip'>{e(c.replace('USDT', ''))} <span id='p{i}_{j}'>"
                        f"{_pz(d.wert_pos(p, p['letzter']) / p['einsatz'] - 1)}</span></span>"
                        for j, (c, p) in enumerate(b["pos"].items())) or "<span class='leise'>wartet auf Signal</span>"
        param = ", ".join(f"{k}={v}" for k, v in b["p"].items())
        if b.get("team"):
            param = "lernt aus jedem Trade aller Bots - nimmt nur, was nachweislich Geld bringt"
        bk.append(f"<div class='bot'><div class='kopf'><span class='name'>{i + 1}. {e(b.get('spitzname', '?'))}</span>"
                  f"<span class='tag {b['seite']}'>{'LONG' if b['seite'] == 'long' else 'SHORT'} {b['hebel']}x</span></div>"
                  f"<div class='leise'>{'Team-Bot' if b.get('team') else e(b['klasse'])} ({e(param)}) &middot; "
                  f"{e(_art(b))} &middot; Ausstieg {e(d.ausstieg(b))} &middot; "
                  f"Risiko {b['risiko']} % &middot; Gen. {b['gen']}{erbe}</div>"
                  f"{_zeugnis_zeile(zeugnis, d.zkey(b))}"
                  f"<div class='wert'><span id='w{i}'>{_zahl(b['wert'])}</span> <span id='wp{i}'>{_pz(b['wert'] / b['start'] - 1)}</span></div>"
                  f"<div class='balken'><div style='width:{ziel:.1%}'></div></div>"
                  f"<div class='chips'>{chips}</div><div class='leise'>"
                  f"{len(b['pos'])} offen &middot; {b['anzahl_trades']} Trades &middot; {quote}<br>"
                  f"<span class='plus'>&#10003; {b.get('richtig', 0)} richtig</span> &middot; "
                  f"<span class='minus'>&#10007; {b.get('falsch', 0)} falsch</span> notiert"
                  + (f"<br>Schatten (ohne Marktfilter, ohne Geld): {_zahl(b['schatten']['wert'])} &middot; "
                     f"{b['schatten']['anzahl_trades']} Trades, {b['schatten'].get('richtig', 0)} richtig, "
                     f"{b['schatten'].get('falsch', 0)} falsch, {len(b['schatten']['pos'])} offen" if b.get("schatten") else "")
                  + "</div></div>")

    # Echtgeld-Reife des Team-Bots
    def _wert(r):
        v = r["wert"]
        if r["name"].startswith("groesster") or r["name"].startswith("besser als Bitcoin"):
            return _pz(v)
        if r["name"].startswith("im besten"):
            return f"Platz im oberen {round(v * 100)} %"
        return e(str(v).replace(".", ","))
    try:
        reife = d.echtgeld_reife(a, dt.datetime.now(dt.timezone.utc)) if a.get("bots") else []
    except Exception:
        reife = a.get("reife") or []
    reife_html = ("<div class='reife'>" + "".join(
        f"<div class='{'plus' if r['ok'] else 'leise'}'>{'&#10003;' if r['ok'] else '&#9675;'} {e(r['name'])} "
        f"<span class='leise'>(jetzt: {_wert(r)})</span></div>" for r in reife) +
        f"<p><b>{sum(r['ok'] for r in reife)} von {len(reife)} erfuellt.</b> <span class='leise'>Erst wenn alle erfuellt sind: "
        f"Probe im Binance-Testnetz, danach entscheidest nur du ueber eine kleine Echtgeld-Freigabe. "
        f"Bis dahin bleibt Echtgeld gesperrt.</span></p></div>") if reife else "<p class='leise'>Noch kein Team-Bot-Lauf.</p>"

    # Bot-Gruppen (Kategorien)
    gruppen_html = ""
    for kat, titel, text in KATEGORIEN:
        idx = [i for i, b in enumerate(bots) if kategorie(b) == kat]
        if not idx:
            continue
        gb = [bots[i] for i in idx]
        schnitt = sum(b["wert"] for b in gb) / len(gb)
        best = max(gb, key=lambda b: b["wert"] / b["start"])
        im_markt = sum(1 for b in gb if b["pos"])
        gruppen_html += (f"<details{' open' if kat in ('team', 'labor', 'meme') else ''}><summary><b>{e(titel)}</b> "
                         f"({len(gb)}) &middot; &Oslash; {_zahl(schnitt)} &middot; bester {e(best.get('spitzname', '?'))} "
                         f"{_zahl(best['wert'])} &middot; {im_markt} im Markt</summary>"
                         f"<p class='leise'>{e(text)}</p><div class='bots'>{''.join(bk[i] for i in idx)}</div></details>")

    # Erfahrungsbuch des Team-Bots
    def _erf_zeilen(liste):
        return "".join(f"<tr><td>{e(k.replace('|', ' &middot; '))}</td><td class='r'>{_zahl(x['n'], 0)}</td>"
                       f"<td class='r'><span class='{'plus' if v >= 0 else 'minus'}'>{v:+.2f}R</span></td></tr>"
                       for k, v, x in liste)
    top_, flop_ = d.erfahrung_top(a, 6), d.erfahrung_top(a, 6, True)
    kopf_ = "<tr><th>Lage (Strategie, Richtung, Kerze, Phase, Stimmung)</th><th class='r'>Trades</th><th class='r'>je Trade</th></tr>"
    erf_html = (f"<p>Gelernt aus <b>{_zahl(a.get('erfahrung_trades', 0))}</b> Trades aller Bots. Der Team-Bot steigt nur ein, wenn "
                f"die Lage im Schnitt mind. +{d.TEAM_MIN_E}R gebracht hat (aus mind. {d.TEAM_MIN_TRADES} Trades), und setzt "
                f"je besser die Erfahrung, desto mehr (2 bis {d.TEAM_RISIKO_MAX} % Risiko). Kippt die Erfahrung, steigt er aus.</p>"
                + (f"<p><b>Was am besten laeuft</b></p><div class='scroll'><table class='tab'>{kopf_}{_erf_zeilen(top_)}</table></div>"
                   f"<p><b>Was am meisten kostet</b></p><div class='scroll'><table class='tab'>{kopf_}{_erf_zeilen(flop_)}</table></div>"
                   if top_ else "<p class='leise'>Noch zu wenig Trades je Lage - das Buch fuellt sich mit jedem Trade.</p>"))

    # Die Firma
    fi = a.get("firma")
    if fi and fi.get("abteilungen"):
        fw = fi.get("wert", sum(b.get("wert", b["geld"]) for b in fi["abteilungen"]))
        zeilen = "".join(
            f"<li><b>{e(b['spitzname'])}</b>: {_zahl(b.get('wert', b['geld']))} &middot; {b['anzahl_trades']} Trades, "
            f"{len(b['pos'])} offen<br><span class='leise'>{e(b.get('beschreibung', ''))}</span></li>"
            for b in fi["abteilungen"])
        firma_html = (f"<p>Firmenkonto <b>{_zahl(fw)}</b> (Start {_zahl(fi['start'])}, {_pz(fw / fi['start'] - 1)}) &middot; "
                      f"gegruendet {e(fi.get('gegruendet', ''))}, letzter Umbau {e(fi.get('umbau', ''))}</p><ul>{zeilen}</ul>"
                      "<p class='leise'>Der Chef gibt jeder Abteilung (je ein Labor-Rezept) ein eigenes Budget: 0,5 % Risiko "
                      "je Trade, hoechstens 10 % gleichzeitig im Markt, Umbau einmal pro Woche. Im Labor war genau diese "
                      "Aufstellung am besten (2018-24 +168 %/Jahr, 2025-26 +74 %/Jahr, groesster Rueckgang -39 %). Das ist "
                      "eher zu optimistisch, weil die Rezepte nach diesen Jahren ausgesucht wurden - live zaehlt.</p>")
    else:
        firma_html = "<p class='leise'>Die Firma wird beim naechsten Lauf gegruendet.</p>"

    # Strategie-Labor
    lab = d.labor_laden() or {}
    if lab.get("rezepte"):
        zeilen = "".join(
            f"<li><b>{_pz(x['robust'])}/Jahr</b> <span class='leise'>(Training 2018-24 {_pz(x['train']['jahr'])}, "
            f"Pruefung 2025-26 {_pz(x['test']['jahr'])}, groesster Rueckgang {_pz(min(x['train']['dd'], x['test']['dd']))}, "
            f"{x['train']['trades'] + x['test']['trades']} Trades)</span><br>{e(x.get('beschreibung', ''))}</li>"
            for x in lab["rezepte"][:5])
        abl = "".join(f"<li>{e(str(x['zeit']))}: <b>{e(str(x['rein']))}</b> ersetzt {e(str(x['raus']))} "
                      f"<span class='leise'>({_zahl(x['raus_wert'])})</span></li>"
                      for x in reversed(a.get("abloesungen", [])[-8:]))
        labor_html = (f"<p>Letzter Labor-Lauf {e(lab['version'])} UTC: <b>{lab['getestet']:,}</b> Rezepte getestet "
                      f"({lab['generationen']} Generationen), <b>{lab['geprueft']}</b> haben auch in der Pruefzeit 2025-26 "
                      f"verdient. Die besten:</p><ol>{zeilen}</ol>"
                      + (f"<p><b>Abloesungen in der Arena</b></p><ul>{abl}</ul>" if abl else "")
                      + "<p class='leise'>Vergangenheit ist keine Garantie - darum muessen sich die Rezepte jetzt live "
                        "in der Arena beweisen. Der Team-Bot hoert zuerst auf sie.</p>")
    else:
        labor_html = "<p class='leise'>Das Labor rechnet noch - das erste Ergebnis kommt nach dem ersten Lauf.</p>"

    # Bot-Chat
    farben = {"gewinn": "plus", "fehler": "minus", "tod": "minus", "sperre": "minus", "ziel": "plus"}
    chat_html = "".join(
        f"<div class='msg {m.get('art', '')}'><b>{e(m['von'])}</b> <span class='leise'>{e(str(m['zeit']))} UTC</span>"
        f"<div class='{farben.get(m.get('art'), '')}'>{e(m['text'])}</div></div>"
        for m in reversed(a.get("chat", [])[-30:])) or "<p class='leise'>Noch keine Gespraeche - nach dem naechsten Lauf geht es los.</p>"
    mk = a.get("markt") or {}
    if mk:
        meld = "".join(f"<li>{e(m.get('titel', ''))} <span class='{'plus' if m.get('richtung', 0) > 0 else 'minus' if m.get('richtung', 0) < 0 else 'leise'}'>"
                       f"({'positiv' if m.get('richtung', 0) > 0 else 'negativ' if m.get('richtung', 0) < 0 else 'neutral'}, "
                       f"{e(str(m.get('status', '')))})</span></li>" for m in mk.get("meldungen", []))
        markt_html = (f"<p>{'<span class=minus>Neue ' + ' und '.join(x.upper() for x in mk.get('sperre', [])) + '-Einstiege pausiert</span>' if mk.get('sperre') else '<span class=plus>Keine Nachrichten-Sperre</span>'}"
                      f" <span class='leise'>&middot; Stand {e(str(mk.get('zeit', ''))[:16].replace('T', ' '))} UTC</span></p>"
                      f"<ul class='liste'>{meld}</ul><p class='leise'>Nachrichten koennen nur Einstiege pausieren - nie selbst kaufen oder verkaufen.</p>")
    else:
        markt_html = "<p class='leise'>Noch keine Nachrichtenlage.</p>"
    sb_ = st.get("dauer_arena", {}).get("schatten_bilanz")
    schatten_html = ""
    if sb_:
        diff = sb_["schatten_wert"] - sb_["echt_wert"]
        schatten_html = (f"<p><b>Schattentrades der Long-Bots</b> (gleiche Strategie ohne Marktfilter, ohne Geld): "
                         f"{sb_['trades']} Trades, <span class=plus>{sb_['richtig']} richtig</span>, "
                         f"<span class=minus>{sb_['falsch']} falsch</span>, {sb_['offen']} offen. "
                         f"Ohne Filter staenden die {sb_['bots']} Long-Bots {_zahl(abs(diff))} "
                         f"{'besser' if diff > 0 else 'schlechter'} da &rarr; der Filter hat bisher "
                         f"<b>{'gekostet' if diff > 0 else 'geschuetzt'}</b>.</p>")
    mw = a.get("marktwissen") or {}
    if mw:
        fng = mw.get("fng")
        fu = mw.get("funding") or {}
        markt_html = (f"<div class='karten'><div class='karte'><div class='leise'>Fear &amp; Greed</div><div class='gross "
                      f"{'minus' if (fng or 50) < 25 else 'plus' if (fng or 50) > 75 else ''}'>{fng if fng is not None else '-'}</div>"
                      f"<div class='leise'>{e(str(mw.get('fng_text') or ''))}</div></div>"
                      f"<div class='karte'><div class='leise'>Funding BTC / ETH</div><div class='gross'>"
                      f"{' / '.join(_zahl((fu.get(k) or 0) * 100, 4) + ' %' for k in ('BTC', 'ETH')) if fu else '-'}</div>"
                      f"<div class='leise'>positiv = Longs zahlen (viele gierig)</div></div></div>"
                      + ("".join(f"<p class='minus'>&#9888; {e(g)}</p>" for g in mw.get("gruende", []))
                         or "<p class='plus'>Kein Marktfilter aktiv.</p>")
                      + "<p class='leise'>Diese Filter haben in der Geschichte die Ergebnisse verbessert und pausieren nur Einstiege. "
                        "Stimmung und Funding werden bei jedem Trade mitgeschrieben, damit das Team spaeter lernt, ob sie helfen.</p>"
                      + markt_html)

    # Letzte Trades
    tr_z = []
    for t in _trades(os.path.join(ordner, "dauer_fehlerbuch.jsonl")):
        g = t.get("gewinn")
        tr_z.append(f"<div class='zeile'><div><b>{e(_kurz_bot(t.get('konto', '')))}</b> <span class='tag "
                    f"{'short' if t.get('short') else 'long'}'>{'SHORT' if t.get('short') else 'LONG'} {t.get('hebel', '')}x</span> "
                    f"<b>{e(t.get('asset', '').replace('USDT', ''))}</b><div class='leise'>{e(str(t.get('tag', '')))} UTC "
                    f"&middot; {e(t.get('grund', ''))} &middot; {e(t.get('lehre', ''))}</div></div><div class='r'>"
                    f"{_pz(t['ergebnis'])}<div class='leise'>{(('+' if g >= 0 else '') + _zahl(g, 2)) if g is not None else ''}</div></div></div>")
    trades = "".join(tr_z) or "<p class='leise'>Noch kein Trade abgeschlossen.</p>"

    fh = [f"<div class='tot'><b>&#10013; {e(t.get('spitzname') or _kurz_bot(t['name']))}</b> <span class='leise'>{e(t['zeit'])} UTC</span><br>"
          f"Endwert {_zahl(t['endwert'])} (Hoch {_zahl(t['hoch'])}) &middot; {t['trades']} Trades &middot; "
          f"{t['liquidationen']} Liquidationen &middot; {t['fehlausbrueche']} Fehlausbrueche<br>"
          f"<span class='leise'>Fehler: {e('; '.join(t.get('fehler', [])) or '-')}</span><br>"
          f"Nachfolger: <b>{e(_kurz_bot(t.get('nachfolger', '-')))}</b> <span class='leise'>"
          f"{e('; '.join(t.get('lehren_weiter', [])) or '')}</span></div>" for t in reversed(a["friedhof"])]
    friedhof = "".join(fh) or "<p class='leise'>Noch kein Bot gestorben.</p>"

    g = a.get("gemeinschaft", {})
    sperren = ", ".join(e(k.replace("USDT|", " ")) for k in sorted(g.get("gesperrt_bis", {})))
    weitere = [e(x) for x in extra_texte if x]
    try:
        import arena, nebenkonto
        for x in (arena.text(st, kurz=False), nebenkonto.text(st)):
            if x:
                weitere.append(e(x))
    except Exception:
        pass
    try:
        from zoneinfo import ZoneInfo
        jetzt = dt.datetime.now(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M")
    except Exception:
        jetzt = dt.datetime.now().strftime("%d.%m.%Y %H:%M")
    aktiv = sum(1 for b in bots if b["pos"])
    rang = sorted((b for b in bots if not b.get("team")), key=lambda b: -b["wert"] / b["start"])[:5]
    titel_kat = dict((k, t) for k, t, _ in KATEGORIEN)
    rang_html = "".join(
        f"<div class='rang'><span class='platz'>{i + 1}</span><span class='rn'><b>{e(b.get('spitzname', '?'))}</b>"
        f"<br><span class='leise'>{e(titel_kat.get(kategorie(b), ''))} &middot; {'Long' if b['seite'] == 'long' else 'Short'}"
        f" {b['hebel']}x</span></span><span class='r'><b>{_zahl(b['wert'])}</b><br>{_pz(b['wert'] / b['start'] - 1)}</span></div>"
        for i, b in enumerate(rang))
    fi_ = a.get("firma") or {}
    firma_kurz = (f"<div class='hero2'><div><div class='leise'>Die Firma</div><div class='gross'>{_zahl(fi_.get('wert', 0))}</div>"
                  f"{_pz(fi_.get('wert', 0) / fi_['start'] - 1) if fi_.get('start') else ''}</div><div class='r leise'>"
                  f"{len(fi_.get('abteilungen', []))} Abteilungen<br>"
                  f"{sum(len(x['pos']) for x in fi_.get('abteilungen', []))} Positionen offen</div></div>") if fi_ else ""
    mw_ = a.get("marktwissen") or {}
    lage = ("<div class='lage'><b>Marktlage:</b> " + (" &middot; ".join(e(g_) for g_ in mw_.get("gruende", [])[:2])
            or f"Fear &amp; Greed {mw_.get('fng', '?')}, keine Marktsperre") + "</div>")
    seite = f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bot-Zentrale</title><style>
*{{box-sizing:border-box}}body{{font-family:system-ui,-apple-system,sans-serif;background:#0b0f14;color:#e6edf3;margin:0 auto;padding:0 12px 40px;max-width:980px}}
header{{background:linear-gradient(135deg,#132033,#0b0f14 70%);margin:0 -12px;padding:16px 14px 12px;border-bottom:1px solid #1d2733}}
h1{{font-size:22px;margin:0;letter-spacing:.3px}}h2{{font-size:16px;margin:22px 0 8px;color:#9ecbff}}
.leise{{color:#8b949e;font-size:12.5px}}.live{{display:inline-block;background:#12261b;color:#3ddc84;border-radius:20px;padding:3px 10px;font-size:12px;margin-top:8px}}
.punkt{{display:inline-block;width:8px;height:8px;border-radius:50%;background:#3ddc84;margin-right:6px;animation:blink 1.6s infinite}}
@keyframes blink{{50%{{opacity:.25}}}}
nav{{position:sticky;top:0;z-index:5;background:#0b0f14ee;backdrop-filter:blur(6px);display:flex;gap:6px;overflow-x:auto;margin:0 -12px;padding:10px 12px;border-bottom:1px solid #1d2733}}
nav a{{flex:0 0 auto;color:#c9d1d9;text-decoration:none;font-size:14px;font-weight:600;padding:7px 13px;border-radius:20px;background:#151b23}}
nav a.an{{background:#1f6feb;color:#fff}}.seite{{display:none}}.seite.an{{display:block}}
.karten{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-top:14px}}
.karte,.bot{{background:#151b23;border:1px solid #1f2933;border-radius:14px;padding:12px}}.gross{{font-size:24px;font-weight:700;margin:4px 0}}
.hero2{{display:flex;justify-content:space-between;align-items:center;background:linear-gradient(135deg,#1a2a44,#151b23);border:1px solid #1f6feb55;border-radius:14px;padding:14px;margin-top:12px}}
.lage{{background:#151b23;border:1px solid #1f2933;border-radius:12px;padding:10px 12px;margin-top:10px;font-size:13.5px}}
.rang{{display:flex;align-items:center;gap:10px;background:#151b23;border:1px solid #1f2933;border-radius:12px;padding:9px 12px;margin-bottom:6px}}
.platz{{width:26px;height:26px;border-radius:50%;background:#1f6feb33;color:#9ecbff;display:flex;align-items:center;justify-content:center;font-weight:700}}.rn{{flex:1}}
.bots{{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px}}
.kopf{{display:flex;justify-content:space-between;align-items:center}}.name{{font-size:19px;font-weight:700}}
.wert{{font-size:18px;font-weight:600;margin:8px 0 6px}}
.tag{{font-size:11px;font-weight:700;border-radius:6px;padding:2px 6px}}.tag.long{{background:#12361f;color:#3ddc84}}.tag.short{{background:#3d1517;color:#ff6b6b}}
.balken{{background:#21262d;height:5px;border-radius:3px;margin-bottom:6px}}.balken div{{background:#9ecbff;height:5px;border-radius:3px;min-width:2px}}
.chips{{display:flex;flex-wrap:wrap;gap:5px;margin:4px 0 6px}}.chip{{background:#21262d;border-radius:6px;padding:2px 7px;font-size:12.5px;font-weight:600}}
.zeile{{display:flex;justify-content:space-between;gap:10px;background:#151b23;border:1px solid #1f2933;border-radius:10px;padding:9px 11px;margin-bottom:6px}}
.r{{text-align:right;white-space:nowrap}}.plus{{color:#3ddc84;font-weight:600}}.minus{{color:#ff6b6b;font-weight:600}}
.tab{{width:100%;border-collapse:collapse;font-size:13px;margin-bottom:10px}}.tab th,.tab td{{padding:6px 5px;border-bottom:1px solid #21262d;text-align:left}}
.tab th{{color:#8b949e;font-weight:600}}.scroll{{overflow-x:auto}}.liste{{margin:0 0 8px 18px;padding:0;font-size:13px;line-height:1.6}}.reife{{background:#151b23;border:1px solid #1f6feb;border-radius:12px;padding:12px;font-size:14px;line-height:1.7}}
.msg{{background:#151b23;border:1px solid #1f2933;border-radius:10px;padding:8px 11px;margin-bottom:6px;font-size:13.5px}}
.msg.team{{border-color:#1f6feb}}.msg.news{{border-color:#8b949e}}.msg.tod{{border-color:#ff6b6b}}.feed{{max-height:520px;overflow-y:auto}}.tot{{background:#151b23;border-left:3px solid #ff6b6b;border-radius:8px;padding:10px;margin-bottom:8px;font-size:13px;line-height:1.5}}
.kurve{{width:100%;height:auto;background:#151b23;border-radius:12px}}.null{{stroke:#8b949e;stroke-dasharray:4 4}}
details{{background:#151b23;border:1px solid #1f2933;border-radius:12px;padding:10px;margin-top:8px}}summary{{cursor:pointer;color:#9ecbff;font-size:14.5px}}
ul,ol{{padding-left:20px;line-height:1.55;font-size:13.5px}}
button{{background:#1f6feb;color:#fff;border:0;border-radius:10px;padding:9px 14px;font-size:14px;font-weight:600;cursor:pointer}}
button:active{{background:#1858c4}}pre{{white-space:pre-wrap;font-size:12px}}.blitz{{animation:blitz 1s}}@keyframes blitz{{0%{{background:#24324a}}}}
a.buch{{display:block;background:#151b23;border:1px solid #1f2933;border-radius:12px;padding:11px 12px;color:#9ecbff;text-decoration:none;font-weight:600;margin-top:10px}}
</style></head><body>
<header><div class="kopf"><h1>&#129302; Bot-Zentrale</h1><button id="neu" onclick="aktualisieren()">&#x21bb; Neu laden</button></div>
<div class="leise">NUR SPIELGELD &middot; {len(a.get('coins', []))} Coins + Memes &middot; Stand {jetzt}</div>
<div class="live" id="live"><span class="punkt"></span>Live-Kurse werden geladen ...</div></header>
<nav id="nav"><a href="#start">&Uuml;berblick</a><a href="#bots">Bots</a><a href="#firma">Firma</a><a href="#labor">Labor &amp; Team</a><a href="#chat">Gespr&auml;ch</a><a href="#mehr">Mehr</a></nav>

<section class="seite" id="s-start">
<div class="karten">{karten}</div>
{firma_kurz}
{lage}
<h2>Rangliste</h2>{rang_html}
<h2>Verlauf</h2>{_kurve(_verlauf(os.path.join(ordner, 'dauer_verlauf.csv')))}
<a class="buch" href="strategie.html">&#128214; Strategie-Buch &ndash; alles, was die Bots zusammen wissen &rarr;</a>
</section>

<section class="seite" id="s-bots">
<h2>Die Bots nach Gruppen <span class="leise">({aktiv} von {len(bots)} im Markt, {len(offen)} Positionen)</span></h2>{gruppen_html}
<details><summary>Alle offenen Positionen im Detail</summary>{offen_html}</details>
</section>

<section class="seite" id="s-firma">
<h2>Die Firma: Abteilungen mit eigenem Budget</h2>{firma_html}
</section>

<section class="seite" id="s-labor">
<h2>Strategie-Labor</h2>{labor_html}
<h2>Team-Bot: Erfahrungsbuch aller Bots</h2>{erf_html}
<h2>Team-Bot: Weg zum Echtgeld</h2>{reife_html}
<h2>Strategie-Vergleich (live)</h2><p class="leise">Durchschnitt der lebenden Bots je Strategie, Ausstieg, Gruppe und Richtung.</p>
<div class="scroll">{_vergleich(bots, lambda b: b['klasse'], 'Strategie')}</div>
<div class="scroll">{_vergleich(bots, d.ausstieg, 'Ausstieg')}</div>
<div class="scroll">{_vergleich(bots, lambda b: titel_kat.get(kategorie(b), '?'), 'Gruppe')}</div>
<div class="scroll">{_vergleich(bots, lambda b: ('LONG' if b['seite'] == 'long' else 'SHORT') + f" {b['hebel']}x", 'Richtung / Hebel')}</div>
<h2>Was die Geschichte sagt</h2>{_geschichte(zeugnis)}
</section>

<section class="seite" id="s-chat">
<h2>Was die Bots sich sagen</h2><div class="feed">{chat_html}</div>
<h2>Letzte Trades</h2><div class='feed'>{trades}</div>
</section>

<section class="seite" id="s-mehr">
<h2>Marktlage und Stimmung</h2>{markt_html}{schatten_html}
<h2>Friedhof</h2>{friedhof}
<details><summary>Gemeinsam gelernt ({g.get('sperren_gesamt', 0)} Sperren bisher)</summary><p>{('Gerade fuer alle gesperrt: ' + sperren) if sperren else 'Zurzeit keine Sperre.'}</p>
<p class="leise">Verlieren alle Bots zusammen 7 von 10 Trades auf einem Coin in einer Richtung, ist diese Kombination 24 Stunden fuer alle gesperrt.</p></details>
<details><summary>Bitcoin-Hauptbot und taegliche Konten</summary>{''.join(f'<pre>{w}</pre>' for w in weitere) or '-'}</details>
<p class="leise">Offene Positionen werden jede Stunde ueberwacht. Kurse laufen live mit; die Seite laedt sich alle 5 Minuten neu.</p>
</section>
<script>
const D = {json.dumps(daten)};
const START = {start};
function fmt(x, nk) {{ return x.toLocaleString('de-DE', {{minimumFractionDigits: nk, maximumFractionDigits: nk}}); }}
function pz(x) {{ return '<span class="' + (x >= 0 ? 'plus' : 'minus') + '">' + (x >= 0 ? '+' : '') + fmt(x * 100, 1) + ' %</span>'; }}
function wertPos(p, k) {{ const r = p.seite === 'long' ? k / p.einstieg - 1 : 1 - k / p.einstieg; return Math.max(0, p.einsatz + p.einsatz * p.hebel * r); }}
function setze(id, h) {{ const el = document.getElementById(id); if (el && el.innerHTML !== h) {{ el.innerHTML = h; el.classList.remove('blitz'); void el.offsetWidth; el.classList.add('blitz'); }} }}
async function tick() {{
  const coins = [...new Set(D.flatMap(b => b.pos.map(p => p.coin)))];
  if (!coins.length) {{ document.getElementById('live').innerHTML = '<span class="punkt"></span>Keine offene Position - nichts live zu rechnen'; return; }}
  try {{
    const q = '/api/v3/ticker/price?symbols=' + encodeURIComponent(JSON.stringify(coins));
    let liste = null;
    for (const quelle of ['https://data-api.binance.vision', 'https://api.binance.com']) {{
      try {{ const r = await fetch(quelle + q, {{cache: 'no-store'}}); if (r.ok) {{ liste = await r.json(); break; }} }} catch (x) {{}}
    }}
    if (!liste) throw new Error('keine Kurse');
    const k = Object.fromEntries(liste.map(x => [x.symbol, parseFloat(x.price)]));
    let gesamt = 0;
    D.forEach(b => {{
      let w = b.geld;
      b.pos.forEach((p, j) => {{
        const kurs = k[p.coin] || p.letzter, v = wertPos(p, kurs); w += v;
        setze('p' + b.id + '_' + j, pz(v / p.einsatz - 1)); setze('d' + b.id + '_' + j, pz(v / p.einsatz - 1));
        setze('k' + b.id + '_' + j, 'Kurs ' + kurs.toPrecision(6));
      }});
      gesamt += w; setze('w' + b.id, fmt(w, 0)); setze('wp' + b.id, pz(w / b.start - 1));
    }});
    setze('gesamt', fmt(gesamt, 0)); setze('gesamt_pz', pz(gesamt / START - 1));
    document.getElementById('live').innerHTML = '<span class="punkt"></span>LIVE &middot; Kurse von ' + new Date().toLocaleTimeString('de-DE');
  }} catch (x) {{ const l = document.getElementById('live'); l.style.background = '#3a2a12'; l.style.color = '#f0b44c';
    l.innerHTML = 'Live-Kurse hier nicht erreichbar (kein Internet oder Vorschau blockiert) - Stand von {jetzt}'; }}
}}
async function aktualisieren() {{
  const k = document.getElementById('neu'); k.textContent = 'Lade ...'; k.disabled = true;
  await tick(); setTimeout(() => location.reload(), 300);
}}
function zeige() {{
  const id = (location.hash || '#start').slice(1);
  const ziel = document.getElementById('s-' + id) ? id : 'start';
  document.querySelectorAll('.seite').forEach(s => s.classList.toggle('an', s.id === 's-' + ziel));
  document.querySelectorAll('#nav a').forEach(x => x.classList.toggle('an', x.getAttribute('href') === '#' + ziel));
}}
window.addEventListener('hashchange', () => {{ zeige(); window.scrollTo(0, 0); }});
zeige();
tick(); setInterval(tick, 15000); setTimeout(() => location.reload(), 300000);
</script></body></html>"""
    pfad = os.path.join(ordner, datei)
    with open(pfad + ".tmp", "w", encoding="utf-8") as f:
        f.write(seite)
    os.replace(pfad + ".tmp", pfad)
    return pfad
