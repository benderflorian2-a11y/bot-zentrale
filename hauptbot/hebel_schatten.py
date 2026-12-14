"""Hebel-Test NUR MIT SPIELGELD: Schattenkonten folgen den Entscheidungen des Bots mit 2x/3x Hebel.
Sie senden NIE eine Order und beeinflussen den Bot nicht - sie zeigen nur, was Hebel gebracht/gekostet haette.
Rechnung je Handelslauf (einmal pro Tag):
  - Bewegung seit dem letzten Lauf x Anteil x Hebel
  - Liquidation, wenn das Tagestief das Konto auf 0 druecken wuerde (vereinfacht: ohne Wartungsmarge
    der Boerse -> in Wirklichkeit wird FRUEHER liquidiert; das Ergebnis ist also eher zu guenstig)
  - Gebuehr 0,15 % auf jede Aenderung des gehebelten Positionswerts
  - Finanzierungskosten 10 % pro Jahr auf den geliehenen Teil (Schaetzung; echte Funding-Raten schwanken)
Start je Konto: zugewiesenes Bot-Kapital. Ist ein Konto liquidiert, bleibt es bei 0 (kein Nachschuss)."""
import datetime as dt

GEBUEHR, FINANZIERUNG_JAHR = 0.0015, 0.10

def aktualisieren(st, hebel_liste, ziel_anteil, preis, tief_seit_letztem, start_kapital, heute=None):
    heute = heute or dt.date.today().isoformat()
    hs = st.setdefault("hebel_schatten", {})
    for L in hebel_liste:
        k = hs.setdefault(str(L), {"konto": float(start_kapital), "anteil": 0.0, "preis": preis, "tag": None,
                                   "hoch": float(start_kapital), "max_minus": 0.0, "liquidiert": None})
        if k["tag"] == heute or k["liquidiert"]:
            continue
        vor = k["preis"]
        if k["anteil"] > 0 and vor:
            tage = 1
            if k["tag"]:
                tage = max(1, (dt.date.fromisoformat(heute) - dt.date.fromisoformat(k["tag"])).days)
            tief = min(tief_seit_letztem or preis, preis)
            if 1 + k["anteil"] * L * (tief / vor - 1) <= 0:
                k.update(konto=0.0, anteil=0.0, liquidiert=heute, max_minus=-1.0, tag=heute, preis=preis)
                continue
            k["konto"] *= 1 + k["anteil"] * L * (preis / vor - 1)
            k["konto"] -= k["konto"] * k["anteil"] * (L - 1) * FINANZIERUNG_JAHR / 365 * tage
        neu = max(0.0, min(1.0, float(ziel_anteil)))
        if abs(neu - k["anteil"]) > 1e-9:
            k["konto"] -= k["konto"] * abs(neu - k["anteil"]) * L * GEBUEHR
            k["anteil"] = neu
        k["konto"] = max(0.0, k["konto"])
        k["hoch"] = max(k["hoch"], k["konto"])
        k["max_minus"] = min(k["max_minus"], k["konto"] / k["hoch"] - 1 if k["hoch"] else -1.0)
        k.update(preis=preis, tag=heute)
    return hs

def text(st, start_kapital):
    hs = st.get("hebel_schatten") or {}
    if not hs:
        return ""
    teile = []
    for L, k in sorted(hs.items(), key=lambda a: float(a[0])):
        if k["liquidiert"]:
            teile.append(f"{L}x: LIQUIDIERT am {k['liquidiert']} (0 USDT)")
        else:
            teile.append(f"{L}x: {k['konto']:.2f} USDT ({k['konto'] / start_kapital - 1:+.1%}, groesstes Minus {k['max_minus']:.1%})")
    return "Hebel-Test (nur Spielgeld, volle Position): " + " | ".join(teile)
