# Strategie-Buch der Bots
Stand 20.12.2026 22:15 - wird bei jedem Lauf automatisch neu geschrieben. Nur Spielgeld.

## Unsere gemeinsame Strategie

**Kandidat fuer den Team-Bot (Labor-Sieger vom 2026-12-20 12:16 UTC):** LONG VolaAusbruch(m=2.98), nur wenn auch MehrfachZeitrahmen(w=25) zustimmt, 4-Std.-Kerzen, Stop 2.4 ATR, Ausstieg ohne, 3x Hebel, 8 % Risiko je Trade, hoechstens 50 % gleichzeitig

Geschichte: 2018-24 +310,0 % pro Jahr, Pruefung 2025-26 +150,6 % pro Jahr, groesster Rueckgang -80,0 %, Trefferquote 33 % in der Pruefzeit.

**Team-Bot Team:** Kontostand 973 (Start 1.000), 14 Trades, 5 richtig / 9 falsch, 0 offen. Hebel 3x, Risiko 8 % je Trade, hoechstens 50 % gleichzeitig. Echtgeld-Kriterien: 1 von 7 erfuellt.

So entscheidet er: Er folgt den Tipps der Bots, die am haeufigsten richtig lagen - die Labor-Rezepte zaehlen zuerst. Echtgeld bleibt gesperrt, bis alle Kriterien erfuellt sind und Florian freigibt.

## Regeln, die gerade gelten

- Fear & Greed 13 (extreme Angst): keine neuen Longs

- Bitcoin faellt (20 Tage): keine neuen Altcoin-Longs

- Stop-Loss ist Pflicht und liegt immer vor der Liquidation.

- Eine Nachricht allein loest nie einen Trade aus - sie kann nur neue Einstiege pausieren.

- Meme-Bots handeln nur Meme-Coins, alle anderen nur die 30 groessten normalen Coins.

## Was wir live gelernt haben

| Gruppe | Trades | Treffer | Ø je Trade | Gewinn |
|---|---|---|---|---|
| Vollgas (100 % Risiko) | 5 | 40 % | +30,9 % | 493 |
| Tagesbots | 1 | 100 % | +20,1 % | 18 |
| Spieler (10x Hebel) | 13 | 38 % | +11,5 % | 142 |
| Studien-Bots (4 Std.) | 43 | 35 % | +2,9 % | 236 |
| Team-Bot | 14 | 36 % | +2,3 % | -24 |

**Strategien live (mind. 5 Trades) - beste oben:**

| Strategie | Trades | Treffer | Ø je Trade |
|---|---|---|---|
| Ausbruch Short | 17 | 41 % | +26,9 % |
| TrendMix Short | 7 | 29 % | +5,1 % |
| Team Short | 14 | 36 % | +2,3 % |
| MehrfachZeitrahmen Short | 27 | 33 % | +0,6 % |
| VolaAusbruch Short | 9 | 33 % | -10,8 % |

Beste Coins: SOXSB +113,0 %, ZEC +25,0 %, NEAR +13,6 %, ETH +5,2 %, BTC +0,8 %.

Schwierigste Coins: BNB -8,0 %, MSTRB -7,0 %, PAXG -6,2 %, BTC +0,8 %, ETH +5,2 %.

Wie Trades enden: Signal weg 54x (+9,4 %), Team uneinig 13x (+4,0 %), Stop 7x (-26,2 %), Gewinnmitnahme 2x (+52,9 %).

## Strategie-Labor: die besten Rezepte

Letzter Lauf 2026-12-20 12:16 UTC: 59.380 Rezepte getestet. 2501 haben auch 2025-26 verdient.

1. +150,6 %/Jahr robust (Training +310,0 %, Pruefung +150,6 %, Rueckgang -80,0 %): LONG VolaAusbruch(m=2.98), nur wenn auch MehrfachZeitrahmen(w=25) zustimmt, 4-Std.-Kerzen, Stop 2.4 ATR, Ausstieg ohne, 3x Hebel, 8 % Risiko je Trade, hoechstens 50 % gleichzeitig

2. +150,2 %/Jahr robust (Training +311,8 %, Pruefung +150,2 %, Rueckgang -80,6 %): LONG VolaAusbruch(m=2.98), nur wenn auch MehrfachZeitrahmen(w=25) zustimmt, 4-Std.-Kerzen, nur Phase auf/seit, Stop 2.6 ATR, Ausstieg ohne, 1x Hebel, 8 % Risiko je Trade, hoechstens 50 % gleichzeitig

3. +109,3 %/Jahr robust (Training +122,8 %, Pruefung +109,3 %, Rueckgang -47,9 %): LONG Momentum(l=250), nur wenn auch VolaAusbruch(m=1.72) zustimmt, 4-Std.-Kerzen, Stop 1.4 ATR, Ausstieg ohne, 3x Hebel, 1 % Risiko je Trade, hoechstens 100 % gleichzeitig

4. +101,2 %/Jahr robust (Training +353,5 %, Pruefung +101,2 %, Rueckgang -84,1 %): LONG Volumen(f=2.59), nur wenn auch TrendMix(stop=0.13) zustimmt, 4-Std.-Kerzen, nur Phase auf, Stop 3.3 ATR, Ausstieg TP5R, 1x Hebel, 5 % Risiko je Trade, hoechstens 50 % gleichzeitig

5. +98,8 %/Jahr robust (Training +337,0 %, Pruefung +98,8 %, Rueckgang -62,0 %): LONG MehrfachZeitrahmen(w=27), nur wenn auch Volumen(f=3.0) zustimmt, 4-Std.-Kerzen, nur Phase auf, Stop 2.6 ATR, Ausstieg ohne, 5x Hebel, 3 % Risiko je Trade, hoechstens 30 % gleichzeitig

6. +96,7 %/Jahr robust (Training +223,3 %, Pruefung +96,7 %, Rueckgang -80,4 %): LONG Momentum(l=250), nur wenn auch Volumen(f=3.16) zustimmt, 4-Std.-Kerzen, Stop 2.6 ATR, Ausstieg ohne, 3x Hebel, 3 % Risiko je Trade, hoechstens 30 % gleichzeitig

7. +93,2 %/Jahr robust (Training +335,2 %, Pruefung +93,2 %, Rueckgang -73,8 %): LONG Volumen(f=3.0), nur wenn auch Momentum(l=147) zustimmt, 4-Std.-Kerzen, nur Phase auf, Stop 2.5 ATR, Ausstieg Sichern, 1x Hebel, 5 % Risiko je Trade, hoechstens 30 % gleichzeitig

8. +91,2 %/Jahr robust (Training +315,8 %, Pruefung +91,2 %, Rueckgang -62,7 %): LONG MehrfachZeitrahmen(w=27), nur wenn auch Volumen(f=3.0) zustimmt, 4-Std.-Kerzen, nur Phase auf, Stop 2.6 ATR, Ausstieg Sichern, 5x Hebel, 3 % Risiko je Trade, hoechstens 30 % gleichzeitig

## Laufende Experimente

- **Vollgas (100 % Risiko):** 5 Bots, Ø 1.216, bester Grizzly 2 1.583, schwaechster 1.000.

- **Scalper (Stundenkerzen):** 4 Bots, Ø 1.000, bester Viper 2 1.000, schwaechster 1.000.

- **Meme-Coin-Bots:** 15 Bots, Ø 1.000, bester Hermelin 2 1.013, schwaechster 996.

- **Marktfilter-Test (Schattentrades):** Ohne Filter stuenden die Long-Bots 1.415 besser da -> der Filter hat bisher gekostet.

## Lehren aus Tod und Abloesung

- 2026-12-20 12:00: Specht 2 ersetzt Kobra (1.000) - LONG VolaAusbruch(m=1.3), nur wenn auch Volumen(f=3.0) zustimmt, Tageskerzen, nur Phase ab/seit, Stop 2.9 ATR, Ausstieg ohne, 3x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig

- 2026-12-20 12:00: Falter 2 ersetzt Wolf (1.000) - LONG Ausbruch(n=20, m=10), nur wenn auch Marktphase(eff=0.39) zustimmt, 4-Std.-Kerzen, nur Phase auf/seit, Stop 3.3 ATR, Ausstieg TP5R, 1x Hebel, 12 % Risiko je Trade, hoechstens 50 % gleichzeitig

- 2026-12-20 12:00: Steinadler 2 ersetzt Orca 2 (992) - SHORT Ausbruch(n=60, m=11), nur wenn auch Momentum(l=120) zustimmt, 4-Std.-Kerzen, nur Phase auf/ab, Stop 2.2 ATR, Ausstieg Sichern, 1x Hebel, 5 % Risiko je Trade, hoechstens 10 % gleichzeitig

- 2026-12-20 12:00: Wildkatze 2 ersetzt Waran (986) - SHORT VolaAusbruch(m=1.66), nur wenn auch Volumen(f=3.0) zustimmt, 4-Std.-Kerzen, nur Phase auf/ab, Stop 1.9 ATR, Ausstieg TP1R, 3x Hebel, 12 % Risiko je Trade, hoechstens 20 % gleichzeitig

- 2026-12-20 12:00: Bueffel 2 ersetzt Falter (984) - SHORT Ausbruch(n=56, m=8), 4-Std.-Kerzen, nur Phase ab, Stop 2.4 ATR, Ausstieg TP5R, 1x Hebel, 12 % Risiko je Trade, hoechstens 20 % gleichzeitig

- 2026-12-20 12:00: Nashorn 2 ersetzt Kojote (984) - LONG Volumen(f=3.0), nur wenn auch Momentum(l=147) zustimmt, 4-Std.-Kerzen, nur Phase auf, Stop 2.5 ATR, Ausstieg Sichern, 1x Hebel, 5 % Risiko je Trade, hoechstens 30 % gleichzeitig

- 2026-12-20 12:00: Gorilla 2 ersetzt Dachs (984) - LONG VolaAusbruch(m=2.98), nur wenn auch MehrfachZeitrahmen(w=25) zustimmt, 4-Std.-Kerzen, nur Phase auf/seit, Stop 2.6 ATR, Ausstieg ohne, 1x Hebel, 8 % Risiko je Trade, hoechstens 50 % gleichzeitig

- 2026-12-20 12:00: Kaiman 2 ersetzt Mamba (984) - LONG VolaAusbruch(m=2.98), nur wenn auch MehrfachZeitrahmen(w=25) zustimmt, 4-Std.-Kerzen, Stop 2.4 ATR, Ausstieg ohne, 3x Hebel, 8 % Risiko je Trade, hoechstens 50 % gleichzeitig

## Gespraech der Bots (neueste zuerst)

- 2026-12-20 20:00 **Schatten-Check:** Die Long-Bots haben ohne Marktfilter (nur zur Probe, ohne Geld) 206 Trades gemacht: 89 richtig, 117 falsch. Ohne Filter staenden sie 2,296 besser da - der Filter hat bisher gekostet.

- 2026-12-20 20:00 **Python 2:** Ich liege vorn mit +50,6%. Mein Rezept: VolaAusbruch SHORT, Ausstieg ohne, 1 richtige und 1 falsche Entscheidungen.

- 2026-12-20 20:00 **Nachrichten-Check:** Neueste Meldung: "North Korean hackers’ record $8B haul, AI IPOs could hit crypto: Asia Express" (negativ, unbestaetigt). Die Nachrichten geben keinen Grund zur Sperre.

- 2026-12-20 16:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.808 gut / 0.0 schlecht), Krake (1.568 gut / 0.694 schlecht), Mamba (1.568 gut / 0.97 schlecht).

- 2026-12-20 16:00 **Schatten-Check:** Die Long-Bots haben ohne Marktfilter (nur zur Probe, ohne Geld) 188 Trades gemacht: 78 richtig, 110 falsch. Ohne Filter staenden sie 1,700 besser da - der Filter hat bisher gekostet.

- 2026-12-20 16:00 **Grizzly 2:** Ich liege vorn mit +51,7%. Mein Rezept: Ausbruch SHORT, Ausstieg ohne, 1 richtige und 2 falsche Entscheidungen.

- 2026-12-20 16:00 **Markt-Check:** Fear & Greed 13 (extreme Angst): keine neuen Longs; Bitcoin faellt (20 Tage): keine neuen Altcoin-Longs. Shorts und bestehende Positionen laufen weiter.

- 2026-12-20 16:00 **Nachrichten-Check:** Neueste Meldung: "North Korean hackers’ record $8B haul, AI IPOs could hit crypto: Asia Express" (negativ, unbestaetigt). Die Nachrichten geben keinen Grund zur Sperre.

- 2026-12-20 15:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.808 gut / 0.0 schlecht), Krake (1.568 gut / 0.694 schlecht), Mamba (1.568 gut / 0.97 schlecht).

- 2026-12-20 15:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.808 gut / 0.0 schlecht), Krake (1.568 gut / 0.694 schlecht), Mamba (1.568 gut / 0.97 schlecht).

- 2026-12-20 12:00 **Labor:** Specht 2 ersetzt Kobra (+0,0%). Neues Rezept: LONG VolaAusbruch(m=1.3), nur wenn auch Volumen(f=3.0) zustimmt, Tageskerzen, nur Phase ab/seit, Stop 2.9 ATR, Ausstieg ohne, 3x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig. Geschichte: Training +82,5%/Jahr, Pruefung 2025-26 +37,7%/Jahr.

- 2026-12-20 12:00 **Labor:** Falter 2 ersetzt Wolf (+0,0%). Neues Rezept: LONG Ausbruch(n=20, m=10), nur wenn auch Marktphase(eff=0.39) zustimmt, 4-Std.-Kerzen, nur Phase auf/seit, Stop 3.3 ATR, Ausstieg TP5R, 1x Hebel, 12 % Risiko je Trade, hoechstens 50 % gleichzeitig. Geschichte: Training +81,0%/Jahr, Pruefung 2025-26 +37,9%/Jahr.

- 2026-12-20 12:00 **Labor:** Steinadler 2 ersetzt Orca 2 (-0,8%). Neues Rezept: SHORT Ausbruch(n=60, m=11), nur wenn auch Momentum(l=120) zustimmt, 4-Std.-Kerzen, nur Phase auf/ab, Stop 2.2 ATR, Ausstieg Sichern, 1x Hebel, 5 % Risiko je Trade, hoechstens 10 % gleichzeitig. Geschichte: Training +39,9%/Jahr, Pruefung 2025-26 +57,6%/Jahr.

- 2026-12-20 12:00 **Labor:** Wildkatze 2 ersetzt Waran (-1,4%). Neues Rezept: SHORT VolaAusbruch(m=1.66), nur wenn auch Volumen(f=3.0) zustimmt, 4-Std.-Kerzen, nur Phase auf/ab, Stop 1.9 ATR, Ausstieg TP1R, 3x Hebel, 12 % Risiko je Trade, hoechstens 20 % gleichzeitig. Geschichte: Training +44,9%/Jahr, Pruefung 2025-26 +100,2%/Jahr.

- 2026-12-20 12:00 **Labor:** Bueffel 2 ersetzt Falter (-1,6%). Neues Rezept: SHORT Ausbruch(n=56, m=8), 4-Std.-Kerzen, nur Phase ab, Stop 2.4 ATR, Ausstieg TP5R, 1x Hebel, 12 % Risiko je Trade, hoechstens 20 % gleichzeitig. Geschichte: Training +67,4%/Jahr, Pruefung 2025-26 +45,5%/Jahr.

- 2026-12-20 12:00 **Labor:** Nashorn 2 ersetzt Kojote (-1,6%). Neues Rezept: LONG Volumen(f=3.0), nur wenn auch Momentum(l=147) zustimmt, 4-Std.-Kerzen, nur Phase auf, Stop 2.5 ATR, Ausstieg Sichern, 1x Hebel, 5 % Risiko je Trade, hoechstens 30 % gleichzeitig. Geschichte: Training +335,2%/Jahr, Pruefung 2025-26 +93,2%/Jahr.

- 2026-12-20 12:00 **Labor:** Gorilla 2 ersetzt Dachs (-1,6%). Neues Rezept: LONG VolaAusbruch(m=2.98), nur wenn auch MehrfachZeitrahmen(w=25) zustimmt, 4-Std.-Kerzen, nur Phase auf/seit, Stop 2.6 ATR, Ausstieg ohne, 1x Hebel, 8 % Risiko je Trade, hoechstens 50 % gleichzeitig. Geschichte: Training +311,8%/Jahr, Pruefung 2025-26 +150,2%/Jahr.

- 2026-12-20 12:00 **Labor:** Kaiman 2 ersetzt Mamba (-1,6%). Neues Rezept: LONG VolaAusbruch(m=2.98), nur wenn auch MehrfachZeitrahmen(w=25) zustimmt, 4-Std.-Kerzen, Stop 2.4 ATR, Ausstieg ohne, 3x Hebel, 8 % Risiko je Trade, hoechstens 50 % gleichzeitig. Geschichte: Training +310,0%/Jahr, Pruefung 2025-26 +150,6%/Jahr.

- 2026-12-20 12:00 **Schatten-Check:** Die Long-Bots haben ohne Marktfilter (nur zur Probe, ohne Geld) 157 Trades gemacht: 70 richtig, 87 falsch. Ohne Filter staenden sie 2,565 besser da - der Filter hat bisher gekostet.

- 2026-12-20 12:00 **Grizzly 2:** Ich liege vorn mit +53,2%. Mein Rezept: Ausbruch SHORT, Ausstieg ohne, 1 richtige und 2 falsche Entscheidungen.

- 2026-12-20 12:00 **Mamba:** SOXSB SHORT mit +56,2% (+51.77) geschlossen. Tipp an alle: Gewinner laufen lassen, bis das Signal dreht - hat sich gelohnt.

- 2026-12-20 12:00 **Grizzly 2:** SOXSB SHORT mit +187,2% (+607.66) geschlossen. Tipp an alle: Gewinner laufen lassen, bis das Signal dreht - hat sich gelohnt.

- 2026-12-20 12:00 **Pelikan:** SOXSB SHORT mit +187,2% (+365.31) geschlossen. Tipp an alle: Gewinner laufen lassen, bis das Signal dreht - hat sich gelohnt.

- 2026-12-20 12:00 **Nachrichten-Check:** Neueste Meldung: "North Korean hackers’ record $8B haul, AI IPOs could hit crypto: Asia Express" (negativ, unbestaetigt). Die Nachrichten geben keinen Grund zur Sperre.

- 2026-12-20 10:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.808 gut / 0.0 schlecht), Krake (1.568 gut / 0.694 schlecht), Mamba (1.568 gut / 0.97 schlecht).

- 2026-12-20 09:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.808 gut / 0.0 schlecht), Krake (1.568 gut / 0.694 schlecht), Mamba (1.568 gut / 0.97 schlecht).

- 2026-12-20 09:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.808 gut / 0.0 schlecht), Krake (1.568 gut / 0.694 schlecht), Mamba (1.568 gut / 0.97 schlecht).

- 2026-12-20 08:00 **Schatten-Check:** Die Long-Bots haben ohne Marktfilter (nur zur Probe, ohne Geld) 147 Trades gemacht: 66 richtig, 81 falsch. Ohne Filter staenden sie 2,987 besser da - der Filter hat bisher gekostet.

- 2026-12-20 08:00 **Grizzly 2:** Ich liege vorn mit +57,8%. Mein Rezept: Ausbruch SHORT, Ausstieg ohne, 0 richtige und 2 falsche Entscheidungen.

- 2026-12-20 08:00 **Nachrichten-Check:** Neueste Meldung: "North Korean hackers’ record $8B haul, AI IPOs could hit crypto: Asia Express" (negativ, unbestaetigt). Die Nachrichten geben keinen Grund zur Sperre.
