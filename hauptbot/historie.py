"""Geschichts-Training (NUR RECHNUNG, sendet nie Orders): jede Strategie-Kombination der Dauer-Arena laeuft ueber
4-Stunden-Kerzen seit 2021 (8 grosse Coins) - durch Bullenmarkt 2021, Crash 2022, Seitwaerts 2023, Anstieg 2024/25
und Fall 2026. Jeder Trade wird der Marktphase seines Coins beim Einstieg zugeordnet:
  auf   = Kurs in den letzten 20 Tagen (120 Kerzen) mehr als +8 % gestiegen
  ab    = mehr als -8 % gefallen
  seit  = dazwischen (seitwaerts)
Ergebnis des Vergleichs (2021-26): auf Stundenkerzen verloren die Regeln nach Kosten fast alle (Profit Factor 0,80),
auf 4-Stunden-Kerzen lagen sie bei 1,00, mit Zeugnis-Filter im Test 2024-26 bei 1,10 (gesperrte Trades: 0,88).
Ergebnis: historie_zeugnis.json - je Kombination und Phase: Trades, Trefferquote, Profit Factor (in R = Vielfachen
des Risikos bis zum Stop). Die Bots nutzen das als Wissen: In einer Phase, in der ihre Regel frueher mit mind.
30 Trades verloren hat (Profit Factor < 1), steigen sie nicht ein.
Regeln wie in dauer_arena.py (Stop stop_atr x ATR, Gewinnmitnahme, Nachziehen, Kosten 0,1 %/Seite, Finanzierung),
aber je Trade gerechnet (ohne Zinseszins zwischen Coins). Grenzen: Vergangenheit ist keine Garantie; bei vielen
getesteten Regeln sieht ein Teil zufaellig gut aus."""
import json, os
import schattenkonto as sk
from kern import strategiebibliothek as sb, indikatoren as ind
from kern.backtest import Daten

KERZE_STD = 4                                   # 4-Stunden-Kerzen wie in der Dauer-Arena
PHASE_STD, PHASE_GRENZE, MIN_TRADES = 480 // KERZE_STD, 0.08, 30
KOSTEN, FINANZ_STUNDE = 0.001, 0.0000125 * KERZE_STD   # Finanzierung je Kerze

def phase(c, i, n=None):
    """Marktphase ueber die letzten 20 Tage (n Kerzen; Standard 120 x 4 Std., bei Tageskerzen 20)."""
    n = n or PHASE_STD
    if i < n:
        return None
    r = c[i] / c[i - n] - 1
    return "auf" if r > PHASE_GRENZE else ("ab" if r < -PHASE_GRENZE else "seit")

def schluessel(klasse, p, seite, ausstieg):
    return f"{seite}|{klasse}|{','.join(f'{k}={v}' for k, v in sorted(p.items()))}|{ausstieg}"

def signale(klasse, p, kz, short):
    k = sk.umkehren(kz) if short else kz
    d = Daten(k["t"], k["c"], k["o"], k["h"], k["l"], k["v"], 365 * 24)
    s = sb.__dict__[klasse](**p)
    s.vorbereiten(d)
    def an(i):
        try:
            return s.signal(i)[0] > 0
        except TypeError:                      # Indikator fuer lange Fenster noch nicht berechnet (Anlaufphase)
            return False
    return [an(i) for i in range(len(d))]

def simulieren(kz, drin, seite, hebel, stop_atr, tp_r, nachziehen, sichern=None, kerze_std=None):
    """Gibt Liste (phase, R-Ergebnis) je Trade zurueck. kerze_std: Stunden je Kerze (4 oder 24)."""
    kerze_std = kerze_std or KERZE_STD
    n_phase, finanz = 480 // kerze_std, 0.0000125 * kerze_std
    c, o, h, l = kz["c"], kz["o"], kz["h"], kz["l"]
    atr = ind.atr(h, l, c)
    lang = seite == "long"
    trades, pos, gesperrt = [], None, False
    for i in range(1, len(c)):
        if pos:
            ende = None
            if lang and l[i] <= pos["stop"]:
                ende = (min(o[i], pos["stop"]), "Stop")
            elif not lang and h[i] >= pos["stop"]:
                ende = (max(o[i], pos["stop"]), "Stop")
            elif tp_r:
                ziel = pos["c0"] * (1 + tp_r * pos["r"]) if lang else pos["c0"] * (1 - tp_r * pos["r"])
                if (lang and h[i] >= ziel) or (not lang and l[i] <= ziel):
                    ende = (max(o[i], ziel) if lang else min(o[i], ziel), "TP")
            if ende is None and nachziehen:
                if lang and h[i] >= pos["c0"] * (1 + pos["r"]):
                    pos["stop"] = max(pos["stop"], h[i] * (1 - pos["r"]))
                elif not lang and l[i] <= pos["c0"] * (1 - pos["r"]):
                    pos["stop"] = min(pos["stop"], l[i] * (1 + pos["r"]))
            if ende is None and sichern:                         # ab +a R: Stop auf +b R (Gewinn gesichert)
                a_, b_ = sichern
                if lang and h[i] >= pos["c0"] * (1 + a_ * pos["r"]):
                    pos["stop"] = max(pos["stop"], pos["c0"] * (1 + b_ * pos["r"]))
                elif not lang and l[i] <= pos["c0"] * (1 - a_ * pos["r"]):
                    pos["stop"] = min(pos["stop"], pos["c0"] * (1 - b_ * pos["r"]))
            if ende is None and not drin[i]:
                ende = (c[i], "Signal")
            pos["std"] += 1
            if ende:
                preis, grund = ende
                bewegung = (preis / pos["c0"] - 1) if lang else (1 - preis / pos["c0"])
                kosten = 2 * KOSTEN + pos["std"] * finanz
                if bewegung <= -0.9 / hebel:                     # Kurs-Luecke ueber die Liquidation
                    bewegung = -1.0 / hebel
                trades.append((pos["phase"], (bewegung - kosten) / pos["r"]))
                gesperrt = grund == "Stop"
                pos = None
                continue
        if not drin[i]:
            gesperrt = False
        elif pos is None and not gesperrt and atr[i] and phase(c, i, n_phase):
            r = min(stop_atr * atr[i] / c[i], 0.6 * 0.9 / hebel)
            pos = {"c0": c[i], "r": r, "stop": c[i] * (1 - r) if lang else c[i] * (1 + r), "std": 0,
                   "phase": phase(c, i, n_phase)}
    return trades

def auswerten(trades):
    z = {}
    for ph in ("auf", "ab", "seit"):
        r = [x for p_, x in trades if p_ == ph]
        gew, verl = sum(x for x in r if x > 0), -sum(x for x in r if x < 0)
        z[ph] = {"trades": len(r), "treffer": round(sum(1 for x in r if x > 0) / len(r), 3) if r else None,
                 "pf": round(gew / verl, 2) if verl else (None if not r else 99.0), "summe_r": round(sum(r), 1)}
    return z

def erlaubt(zeugnis, schl, ph):
    """True, wenn die Regel in dieser Phase nicht nachweislich verloren hat (sonst False)."""
    if not zeugnis or not ph:
        return True
    e = (zeugnis.get("kombis", {}).get(schl) or {}).get(ph)
    if not e or e["trades"] < MIN_TRADES or e["pf"] is None:
        return True
    return e["pf"] >= 1.0

def laden(pfad):
    if pfad and os.path.exists(pfad):
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    return None
