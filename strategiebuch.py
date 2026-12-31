"""Das gemeinsame Strategie-Buch aller Bots (wird bei jedem Arena-Lauf neu geschrieben, NUR SPIELGELD).
Ein Dokument, in dem alles steht: die aktuelle gemeinsame Strategie, die Regeln, die gerade gelten, was die Bots
live gelernt haben (nach Gruppe, Strategie, Richtung und Coin), die Labor-Ergebnisse, die laufenden Experimente,
die Lehren aus Tod und Abloesung und das Gespraech der Bots. -> strategie.html (Live-Seite) und STRATEGIE.md."""
import datetime as dt, html, os
from collections import defaultdict

import dauer_arena as d

def _pz(x):
    return f"{x * 100:+.1f} %".replace(".", ",")

def _q(x):
    return f"{x * 100:.0f} %"

def _z(x):
    return f"{x:,.0f}".replace(",", ".")

def _gruppe(b):
    import uebersicht
    return dict((k, t) for k, t, _ in uebersicht.KATEGORIEN).get(uebersicht.kategorie(b), "?")

def _statistik(trades):
    """trades: Liste von (bot, trade) -> Anzahl, Trefferquote, Ø Ergebnis je Trade (auf den Einsatz), Gewinn gesamt."""
    n = len(trades)
    if not n:
        return None
    treffer = sum(1 for _, t in trades if t["ergebnis"] > 0) / n
    schnitt = sum(t["ergebnis"] for _, t in trades) / n
    gewinn = sum(t.get("gewinn", 0) for _, t in trades)
    return n, treffer, schnitt, gewinn

def _tabelle(zeilen, kopf):
    return {"art": "tabelle", "kopf": kopf, "zeilen": zeilen}

def abschnitte(st, jetzt=None):
    a = st.get("dauer_arena", {})
    bots = a.get("bots", [])
    alle = [(b, t) for b in bots for t in b.get("trades", [])]
    lab = d.labor_laden() or {}
    team = next((b for b in bots if b.get("team")), None)
    s = []

    # 1. Gemeinsame Strategie
    teil = []
    if lab.get("rezepte"):
        ch = lab["rezepte"][0]
        teil.append(f"**Kandidat fuer den Team-Bot (Labor-Sieger vom {lab['version']} UTC):** {ch.get('beschreibung', '')}")
        teil.append(f"Geschichte: 2018-24 {_pz(ch['train']['jahr'])} pro Jahr, Pruefung 2025-26 {_pz(ch['test']['jahr'])} "
                    f"pro Jahr, groesster Rueckgang {_pz(min(ch['train']['dd'], ch['test']['dd']))}, "
                    f"Trefferquote {_q(ch['test'].get('treffer') or 0)} in der Pruefzeit.")
    if team:
        reife = a.get("reife") or []
        teil.append(f"**Team-Bot {team.get('spitzname', '')}:** Kontostand {_z(team['wert'])} (Start {_z(team['start'])}), "
                    f"{team['anzahl_trades']} Trades, {team.get('richtig', 0)} richtig / {team.get('falsch', 0)} falsch, "
                    f"{len(team['pos'])} offen. Hebel {team['hebel']}x, Risiko {team['risiko']} % je Trade, hoechstens "
                    f"{team.get('offen', 30)} % gleichzeitig. Echtgeld-Kriterien: {sum(r['ok'] for r in reife)} von {len(reife)} erfuellt.")
        teil.append("So entscheidet er: Er folgt den Tipps der Bots, die am haeufigsten richtig lagen - die Labor-Rezepte "
                    "zaehlen zuerst. Echtgeld bleibt gesperrt, bis alle Kriterien erfuellt sind und Florian freigibt.")
    top_ = d.erfahrung_top(a, 8)
    teil.append(f"**Erfahrungsbuch:** {a.get('erfahrung_trades', 0)} Trades aller Bots ausgewertet. Der Team-Bot handelt "
                "nur Lagen, die nachweislich Geld bringen:" if top_ else "**Erfahrungsbuch:** fuellt sich gerade.")
    teil += [f"- {k.replace('|', ' / ')}: {v:+.2f}R je Trade aus {x['n']:.0f} Trades" for k, v, x in top_]
    s.append(("Unsere gemeinsame Strategie", teil))

    fi = a.get("firma")
    if fi and fi.get("abteilungen"):
        fw = fi.get("wert", 0)
        ft = [f"Firmenkonto {_z(fw)} (Start {_z(fi['start'])}, {_pz(fw / fi['start'] - 1)}), letzter Umbau {fi.get('umbau')}. "
              "Jede Abteilung handelt ein Labor-Rezept mit eigenem Budget, 0,5 % Risiko je Trade, hoechstens 10 % "
              "gleichzeitig. Labor-Test dieser Aufstellung: 2018-24 +168 %/Jahr, 2025-26 +74 %/Jahr, Rueckgang -39 % "
              "(eher optimistisch)."]
        ft += [f"- {x['spitzname']}: {_z(x.get('wert', x['geld']))}, {x['anzahl_trades']} Trades, {len(x['pos'])} offen - "
               f"{x.get('beschreibung', '')}" for x in fi["abteilungen"]]
        s.append(("Die Firma", ft))

    # 2. Regeln, die gerade gelten
    mw = a.get("marktwissen") or {}
    regeln = [f"- {g}" for g in mw.get("gruende", [])]
    sperren = (a.get("gemeinschaft") or {}).get("gesperrt_bis", {})
    if sperren:
        regeln.append("- Gemeinsam gesperrt (7 von 10 Trades verloren): " + ", ".join(
            k.replace("USDT", "").replace("|", " ") for k in sperren))
    regeln += ["- Seit 27.12.: Die Arena-Bots handeln auch bei extremer Angst und fallendem Bitcoin, um Erfahrung zu "
               "sammeln. Nur die Firma behaelt die im Labor getesteten Marktpausen.",
               "- Florians Regel seit 22.12.: alle Arena-Bots ausser dem Team-Bot setzen 100 % Risiko je Trade, "
               "nehmen den Gewinn bei +1,5 x Stop-Abstand mit (spaetestens bei +12 % Kursbewegung), sichern ab "
               "+1 x Stop-Abstand den Einstand und reinvestieren alles.",
               "- Seit 31.12.: Gewinn-Ratsche fuer alle - ab +4 % Kursgewinn bleiben immer 60 % des besten Standes gesichert.",
               "- Stop-Loss ist Pflicht und liegt immer vor der Liquidation.",
               "- Eine Nachricht allein loest nie einen Trade aus - sie kann nur neue Einstiege pausieren.",
               "- Meme-Bots handeln nur Meme-Coins, alle anderen nur die 30 groessten normalen Coins."]
    s.append(("Regeln, die gerade gelten", regeln))

    # 3. Was wir live gelernt haben
    gr = defaultdict(list)
    for b, t in alle:
        gr[_gruppe(b)].append((b, t))
    zeilen = []
    for name, tr in sorted(gr.items(), key=lambda x: -(_statistik(x[1])[2])):
        n, q, m, g = _statistik(tr)
        zeilen.append([name, str(n), _q(q), _pz(m), _z(g)])
    gelernt = [_tabelle(zeilen, ["Gruppe", "Trades", "Treffer", "Ø je Trade", "Gewinn"])] if zeilen else ["Noch keine fertigen Trades."]
    strat = defaultdict(list)
    for b, t in alle:
        strat[f"{b['klasse']} {'Short' if t.get('short') else 'Long'}"].append((b, t))
    st_zeilen = [(k, _statistik(v)) for k, v in strat.items() if len(v) >= 5]
    st_zeilen.sort(key=lambda x: -x[1][2])
    if st_zeilen:
        gelernt.append("**Strategien live (mind. 5 Trades) - beste oben:**")
        gelernt.append(_tabelle([[k, str(v[0]), _q(v[1]), _pz(v[2])] for k, v in st_zeilen],
                                ["Strategie", "Trades", "Treffer", "Ø je Trade"]))
    coin = defaultdict(list)
    for b, t in alle:
        coin[t["asset"].replace("USDT", "")].append((b, t))
    c_z = sorted(((k, _statistik(v)) for k, v in coin.items() if len(v) >= 5), key=lambda x: -x[1][2])
    if c_z:
        gelernt.append("Beste Coins: " + ", ".join(f"{k} {_pz(v[2])}" for k, v in c_z[:5]) + ".")
        gelernt.append("Schwierigste Coins: " + ", ".join(f"{k} {_pz(v[2])}" for k, v in c_z[-5:][::-1]) + ".")
    gruende = defaultdict(list)
    for b, t in alle:
        gruende[t["grund"]].append((b, t))
    gelernt.append("Wie Trades enden: " + ", ".join(
        f"{k} {len(v)}x ({_pz(_statistik(v)[2])})" for k, v in sorted(gruende.items(), key=lambda x: -len(x[1]))) + ".")
    s.append(("Was wir live gelernt haben", gelernt))

    # 4. Labor
    lt = []
    if lab.get("rezepte"):
        lt.append(f"Letzter Lauf {lab['version']} UTC: {lab['getestet']:,} Rezepte getestet, {lab['geprueft']} haben auch "
                  f"2025-26 verdient.".replace(",", "."))
        lt += [f"{i + 1}. {_pz(x['robust'])}/Jahr robust (Training {_pz(x['train']['jahr'])}, Pruefung {_pz(x['test']['jahr'])}, "
               f"Rueckgang {_pz(min(x['train']['dd'], x['test']['dd']))}): {x.get('beschreibung', '')}"
               for i, x in enumerate(lab["rezepte"][:8])]
    else:
        lt.append("Noch kein Labor-Ergebnis.")
    s.append(("Strategie-Labor: die besten Rezepte", lt))

    # 4b. Ideen von ChatGPT
    cg = lab.get("chatgpt") or []
    if cg:
        ct = [f"ChatGPT ({cg[0].get('von', '?')}) hat am {lab.get('chatgpt_datum', '?')} UTC {len(cg)} Ideen geliefert, "
              f"{sum(1 for x in cg if x['geprueft'])} haben den Labor-Test bestanden. Die besten kommen als Startpunkt "
              f"in die Evolution."]
        ct += [f"- {'BESTANDEN' if x['geprueft'] else 'durchgefallen'} (Training {_pz(x['train']['jahr'])}, Pruefung "
               f"{_pz(x['test']['jahr'])}): {x['beschreibung']} - Idee: {x.get('begruendung', '')}" for x in cg[:10]]
        s.append(("Ideen von ChatGPT", ct))

    # 5. Experimente
    ex = []
    for kat in ("Vollgas (100 % Risiko)", "Scalper (Stundenkerzen)", "Meme-Coin-Bots"):
        gb = [b for b in bots if _gruppe(b) == kat]
        if gb:
            ex.append(f"- **{kat}:** {len(gb)} Bots, Ø {_z(sum(b['wert'] for b in gb) / len(gb))}, "
                      f"bester {max(gb, key=lambda b: b['wert']).get('spitzname', '?')} {_z(max(b['wert'] for b in gb))}, "
                      f"schwaechster {_z(min(b['wert'] for b in gb))}.")
    sb_ = a.get("schatten_bilanz")
    if sb_:
        diff = sb_["schatten_wert"] - sb_["echt_wert"]
        ex.append(f"- **Marktfilter-Test (Schattentrades):** Ohne Filter stuenden die Long-Bots {_z(abs(diff))} "
                  f"{'besser' if diff > 0 else 'schlechter'} da -> der Filter hat bisher {'gekostet' if diff > 0 else 'geschuetzt'}.")
    s.append(("Laufende Experimente", ex or ["-"]))

    # 6. Lehren
    le = [f"- {x['zeit']}: {x['rein']} ersetzt {x['raus']} ({_z(x['raus_wert'])}) - {x.get('rezept', '')}"
          for x in reversed(a.get("abloesungen", [])[-8:])]
    for t in reversed(a.get("friedhof", [])[-8:]):
        le.append(f"- Gestorben: {t.get('spitzname', t.get('name', '?'))} - " + "; ".join(t.get("lehren", [])[-3:]))
    s.append(("Lehren aus Tod und Abloesung", le or ["Noch kein Bot gestorben oder abgeloest."]))

    # 7. Gespraech
    s.append(("Gespraech der Bots (neueste zuerst)",
              [f"- {c['zeit']} **{c['von']}:** {c['text']}" for c in reversed(a.get("chat", [])[-30:])]))
    return s

def als_markdown(s, stand):
    out = [f"# Strategie-Buch der Bots", f"Stand {stand} - wird bei jedem Lauf automatisch neu geschrieben. Nur Spielgeld.", ""]
    for titel, teile in s:
        out += [f"## {titel}", ""]
        for x in teile:
            if isinstance(x, dict):
                out.append("| " + " | ".join(x["kopf"]) + " |")
                out.append("|" + "---|" * len(x["kopf"]))
                out += ["| " + " | ".join(z) + " |" for z in x["zeilen"]]
            else:
                out.append(x)
            out.append("")
    return "\n".join(out)

def _inline(t):
    t = html.escape(t)
    while "**" in t:
        t = t.replace("**", "<b>", 1).replace("**", "</b>", 1)
    return t

def als_html(s, stand):
    teile = []
    for titel, xs in s:
        teile.append(f"<h2>{html.escape(titel)}</h2>")
        liste = []
        for x in xs:
            if isinstance(x, dict):
                teile.append("<table><tr>" + "".join(f"<th>{html.escape(k)}</th>" for k in x["kopf"]) + "</tr>" + "".join(
                    "<tr>" + "".join(f"<td>{html.escape(z)}</td>" for z in r) + "</tr>" for r in x["zeilen"]) + "</table>")
            elif x.startswith("- "):
                teile.append(f"<li>{_inline(x[2:])}</li>")
            else:
                teile.append(f"<p>{_inline(x)}</p>")
    return f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Strategie-Buch der Bots</title><style>
body{{background:#0d1117;color:#e6edf3;font:15px/1.5 system-ui,sans-serif;margin:0;padding:14px;max-width:900px}}
h1{{font-size:21px;margin:4px 0}}h2{{font-size:17px;color:#9ecbff;margin-top:22px;border-bottom:1px solid #30363d}}
table{{border-collapse:collapse;width:100%;font-size:13px;margin:6px 0}}th,td{{border-bottom:1px solid #21262d;padding:4px;text-align:left}}
li{{margin:4px 0 4px 16px}}a{{color:#9ecbff}}.leise{{color:#8b949e;font-size:13px}}</style></head><body>
<a href="index.html">&larr; zur Bot-Zentrale</a><h1>Strategie-Buch der Bots</h1>
<div class="leise">Stand {html.escape(stand)} &middot; wird bei jedem Lauf (alle 20 Min.) automatisch neu geschrieben &middot; NUR SPIELGELD</div>
{''.join(teile)}</body></html>"""

def erstellen(st, ordner):
    stand = dt.datetime.now(dt.timezone.utc).astimezone().strftime("%d.%m.%Y %H:%M")
    s = abschnitte(st)
    with open(os.path.join(ordner, "STRATEGIE.md"), "w", encoding="utf-8") as f:
        f.write(als_markdown(s, stand))
    with open(os.path.join(ordner, "strategie.html"), "w", encoding="utf-8") as f:
        f.write(als_html(s, stand))
