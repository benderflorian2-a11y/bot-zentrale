# Strategie-Buch der Bots
Stand 27.12.2026 05:27 - wird bei jedem Lauf automatisch neu geschrieben. Nur Spielgeld.

## Unsere gemeinsame Strategie

**Kandidat fuer den Team-Bot (Labor-Sieger vom 2026-12-26 12:43 UTC):** LONG Volumen(f=3.0), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 3.3 ATR, Ausstieg ohne, 2x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig

Geschichte: 2018-24 +579,4 % pro Jahr, Pruefung 2025-26 +420,3 % pro Jahr, groesster Rueckgang -84,2 %, Trefferquote 42 % in der Pruefzeit.

**Team-Bot Team:** Kontostand 996 (Start 1.000), 19 Trades, 6 richtig / 13 falsch, 0 offen. Hebel 2x, Risiko 8 % je Trade, hoechstens 100 % gleichzeitig. Echtgeld-Kriterien: 1 von 7 erfuellt.

So entscheidet er: Er folgt den Tipps der Bots, die am haeufigsten richtig lagen - die Labor-Rezepte zaehlen zuerst. Echtgeld bleibt gesperrt, bis alle Kriterien erfuellt sind und Florian freigibt.

## Regeln, die gerade gelten

- Fear & Greed 16 (extreme Angst): keine neuen Longs

- Florians Regel seit 22.12.: alle Arena-Bots ausser dem Team-Bot setzen 100 % Risiko je Trade, nehmen den Gewinn bei +1,5 x Stop-Abstand mit, sichern ab +1 x Stop-Abstand den Einstand und reinvestieren alles.

- Stop-Loss ist Pflicht und liegt immer vor der Liquidation.

- Eine Nachricht allein loest nie einen Trade aus - sie kann nur neue Einstiege pausieren.

- Meme-Bots handeln nur Meme-Coins, alle anderen nur die 30 groessten normalen Coins.

## Was wir live gelernt haben

| Gruppe | Trades | Treffer | Ø je Trade | Gewinn |
|---|---|---|---|---|
| Spieler (10x Hebel) | 12 | 58 % | +31,7 % | 264 |
| Labor-Rezepte | 8 | 38 % | +3,8 % | 1.436 |
| Team-Bot | 19 | 32 % | +1,1 % | -1 |
| Meme-Coin-Bots | 9 | 33 % | -0,9 % | 7 |
| Studien-Bots (4 Std.) | 33 | 33 % | -1,2 % | 88 |
| Tagesbots | 1 | 0 % | -9,5 % | -9 |

**Strategien live (mind. 5 Trades) - beste oben:**

| Strategie | Trades | Treffer | Ø je Trade |
|---|---|---|---|
| Ausbruch Short | 15 | 47 % | +24,2 % |
| Team Short | 19 | 32 % | +1,1 % |
| MehrfachZeitrahmen Short | 20 | 40 % | +0,1 % |
| TrendMix Short | 13 | 23 % | -4,5 % |
| TrendMix Long | 6 | 17 % | -8,2 % |

Beste Coins: SOXSB +63,1 %, NEAR +19,4 %, ZEC +16,4 %.

Schwierigste Coins: ZEC +16,4 %, NEAR +19,4 %, SOXSB +63,1 %.

Wie Trades enden: Signal weg 35x (+4,3 %), Stop 21x (-17,8 %), Team uneinig 18x (+2,3 %), Gewinnmitnahme 8x (+69,4 %).

## Strategie-Labor: die besten Rezepte

Letzter Lauf 2026-12-26 12:43 UTC: 54.660 Rezepte getestet. 2679 haben auch 2025-26 verdient.

1. +420,3 %/Jahr robust (Training +579,4 %, Pruefung +420,3 %, Rueckgang -84,2 %): LONG Volumen(f=3.0), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 3.3 ATR, Ausstieg ohne, 2x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig

2. +413,6 %/Jahr robust (Training +482,5 %, Pruefung +413,6 %, Rueckgang -84,9 %): LONG Volumen(f=3.07), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 3.3 ATR, Ausstieg ohne, 5x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig

3. +264,6 %/Jahr robust (Training +276,5 %, Pruefung +264,6 %, Rueckgang -81,8 %): LONG Momentum(l=64), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.7 ATR, Ausstieg Sichern2, 5x Hebel, 5 % Risiko je Trade, hoechstens 100 % gleichzeitig

4. +261,3 %/Jahr robust (Training +273,4 %, Pruefung +261,3 %, Rueckgang -84,0 %): LONG VolaAusbruch(m=2.4), nur wenn auch MehrfachZeitrahmen(w=25) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.6 ATR, Ausstieg ohne, 2x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig

5. +254,7 %/Jahr robust (Training +254,7 %, Pruefung +264,1 %, Rueckgang -79,2 %): LONG VolaAusbruch(m=3.0), nur wenn auch MehrfachZeitrahmen(w=25) zustimmt, 4-Std.-Kerzen, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.4 ATR, Ausstieg ohne, 1x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig

6. +240,3 %/Jahr robust (Training +240,3 %, Pruefung +320,0 %, Rueckgang -79,8 %): LONG MehrfachZeitrahmen(w=24), nur wenn auch VolaAusbruch(m=2.46) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.6 ATR, Ausstieg ohne, 2x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig

7. +232,1 %/Jahr robust (Training +542,0 %, Pruefung +232,1 %, Rueckgang -79,4 %): LONG Momentum(l=47), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst, Stop 2.3 ATR, Ausstieg ohne, 3x Hebel, 5 % Risiko je Trade, hoechstens 50 % gleichzeitig

8. +207,1 %/Jahr robust (Training +377,1 %, Pruefung +207,1 %, Rueckgang -78,0 %): LONG MehrfachZeitrahmen(w=16), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.7 ATR, Ausstieg Sichern, 2x Hebel, 5 % Risiko je Trade, hoechstens 50 % gleichzeitig

## Laufende Experimente

- **Vollgas (100 % Risiko):** 3 Bots, Ø 1.000, bester Barrakuda 2 1.000, schwaechster 1.000.

- **Scalper (Stundenkerzen):** 4 Bots, Ø 1.000, bester Viper 2 1.000, schwaechster 1.000.

- **Meme-Coin-Bots:** 15 Bots, Ø 1.000, bester Hermelin 2 1.066, schwaechster 972.

- **Marktfilter-Test (Schattentrades):** Ohne Filter stuenden die Long-Bots 9.887 schlechter da -> der Filter hat bisher geschuetzt.

## Lehren aus Tod und Abloesung

- 2026-12-26 12:00: Puma ersetzt Gorilla (1.000) - LONG Ausbruch(n=25, m=26), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.7 ATR, Ausstieg TP5R, 1x Hebel, 3 % Risiko je Trade, hoechstens 100 % gleichzeitig

- 2026-12-26 12:00: Luchs ersetzt Specht 2 (1.000) - LONG Ausbruch(n=22, m=18), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.7 ATR, Ausstieg Sichern, 3x Hebel, 5 % Risiko je Trade, hoechstens 50 % gleichzeitig

- 2026-12-26 12:00: Tiger ersetzt Falter 2 (1.000) - LONG MehrfachZeitrahmen(w=16), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.7 ATR, Ausstieg Sichern, 2x Hebel, 5 % Risiko je Trade, hoechstens 50 % gleichzeitig

- 2026-12-26 12:00: Falke ersetzt Hai 3 (976) - LONG Momentum(l=47), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst, Stop 2.3 ATR, Ausstieg ohne, 3x Hebel, 5 % Risiko je Trade, hoechstens 50 % gleichzeitig

- 2026-12-26 12:00: Kobra ersetzt Kondor 2 (973) - LONG MehrfachZeitrahmen(w=24), nur wenn auch VolaAusbruch(m=2.46) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.6 ATR, Ausstieg ohne, 2x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig

- 2026-12-26 12:00: Wolf ersetzt Steinadler 2 (965) - LONG Momentum(l=64), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.7 ATR, Ausstieg Sichern2, 5x Hebel, 5 % Risiko je Trade, hoechstens 100 % gleichzeitig

- 2026-12-26 12:00: Orca 2 ersetzt Wildkatze 2 (960) - LONG Volumen(f=3.07), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 3.3 ATR, Ausstieg ohne, 5x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig

- 2026-12-26 12:00: Waran ersetzt Lemur (958) - SHORT MehrfachZeitrahmen(w=10), 4-Std.-Kerzen, nur Phase ab, Stop 3.9 ATR, Ausstieg TP2R, 2x Hebel, 12 % Risiko je Trade, hoechstens 20 % gleichzeitig

## Gespraech der Bots (neueste zuerst)

- 2026-12-27 04:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.694 gut / 0.0 schlecht), Krake (1.346 gut / 0.596 schlecht), Mamba (1.346 gut / 0.833 schlecht).

- 2026-12-27 04:00 **Schatten-Check:** Die Long-Bots haben ohne Marktfilter (nur zur Probe, ohne Geld) 1094 Trades gemacht: 341 richtig, 753 falsch. Ohne Filter staenden sie 9,876 schlechter da - der Filter hat bisher geschuetzt.

- 2026-12-27 04:00 **Viper:** Ich liege vorn mit +117,1%. Mein Rezept: Momentum LONG, Ausstieg TP1.5R, 2 richtige und 0 falsche Entscheidungen.

- 2026-12-27 04:00 **Nachrichten-Check:** Neueste Meldung: "Bitcoin ETFs draw $282M on Christmas Eve, reversing weekly outflows" (negativ, unbestaetigt). Die Nachrichten geben keinen Grund zur Sperre.

- 2026-12-27 00:00 **Schatten-Check:** Die Long-Bots haben ohne Marktfilter (nur zur Probe, ohne Geld) 1056 Trades gemacht: 332 richtig, 724 falsch. Ohne Filter staenden sie 9,430 schlechter da - der Filter hat bisher geschuetzt.

- 2026-12-27 00:00 **Viper:** Ich liege vorn mit +114,3%. Mein Rezept: Momentum LONG, Ausstieg TP1.5R, 2 richtige und 0 falsche Entscheidungen.

- 2026-12-27 00:00 **Nachrichten-Check:** Neueste Meldung: "Bitcoin ETFs draw $282M on Christmas Eve, reversing weekly outflows" (negativ, unbestaetigt). Die Nachrichten geben keinen Grund zur Sperre.

- 2026-12-26 23:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.694 gut / 0.0 schlecht), Krake (1.346 gut / 0.596 schlecht), Mamba (1.346 gut / 0.833 schlecht).

- 2026-12-26 22:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.694 gut / 0.0 schlecht), Krake (1.346 gut / 0.596 schlecht), Mamba (1.346 gut / 0.833 schlecht).

- 2026-12-26 22:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.694 gut / 0.0 schlecht), Krake (1.346 gut / 0.596 schlecht), Mamba (1.346 gut / 0.833 schlecht).

- 2026-12-26 20:00 **Schatten-Check:** Die Long-Bots haben ohne Marktfilter (nur zur Probe, ohne Geld) 1040 Trades gemacht: 330 richtig, 710 falsch. Ohne Filter staenden sie 8,688 schlechter da - der Filter hat bisher geschuetzt.

- 2026-12-26 20:00 **Viper:** Ich liege vorn mit +85,1%. Mein Rezept: Momentum LONG, Ausstieg TP1.5R, 2 richtige und 0 falsche Entscheidungen.

- 2026-12-26 20:00 **Markt-Check:** Fear & Greed 15 (extreme Angst): keine neuen Longs. Shorts und bestehende Positionen laufen weiter.

- 2026-12-26 20:00 **Nachrichten-Check:** Neueste Meldung: "Bitcoin ETFs draw $282M on Christmas Eve, reversing weekly outflows" (negativ, unbestaetigt). Die Nachrichten geben keinen Grund zur Sperre.

- 2026-12-26 17:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.694 gut / 0.0 schlecht), Krake (1.346 gut / 0.596 schlecht), Mamba (1.346 gut / 0.833 schlecht).

- 2026-12-26 16:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.694 gut / 0.0 schlecht), Krake (1.346 gut / 0.596 schlecht), Mamba (1.346 gut / 0.833 schlecht).

- 2026-12-26 16:00 **Team:** Auf diese Tipps hoere ich am meisten: Frettchen (0.694 gut / 0.0 schlecht), Krake (1.346 gut / 0.596 schlecht), Mamba (1.346 gut / 0.833 schlecht).

- 2026-12-26 16:00 **Schatten-Check:** Die Long-Bots haben ohne Marktfilter (nur zur Probe, ohne Geld) 1032 Trades gemacht: 327 richtig, 705 falsch. Ohne Filter staenden sie 8,614 schlechter da - der Filter hat bisher geschuetzt.

- 2026-12-26 16:00 **Viper:** Ich liege vorn mit +76,0%. Mein Rezept: Momentum LONG, Ausstieg TP1.5R, 2 richtige und 0 falsche Entscheidungen.

- 2026-12-26 16:00 **Viper:** SPCXB LONG mit +0,4% (+6.82) geschlossen. Tipp an alle: Gewinner laufen lassen, bis das Signal dreht - hat sich gelohnt.

- 2026-12-26 16:00 **Nachrichten-Check:** Neueste Meldung: "Bitcoin ETFs draw $282M on Christmas Eve, reversing weekly outflows" (negativ, unbestaetigt). Die Nachrichten geben keinen Grund zur Sperre.

- 2026-12-26 12:00 **Labor:** Puma ersetzt Gorilla (+0,0%). Neues Rezept: LONG Ausbruch(n=25, m=26), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.7 ATR, Ausstieg TP5R, 1x Hebel, 3 % Risiko je Trade, hoechstens 100 % gleichzeitig. Geschichte: Training +246,9%/Jahr, Pruefung 2025-26 +174,9%/Jahr.

- 2026-12-26 12:00 **Labor:** Luchs ersetzt Specht 2 (+0,0%). Neues Rezept: LONG Ausbruch(n=22, m=18), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.7 ATR, Ausstieg Sichern, 3x Hebel, 5 % Risiko je Trade, hoechstens 50 % gleichzeitig. Geschichte: Training +359,4%/Jahr, Pruefung 2025-26 +203,9%/Jahr.

- 2026-12-26 12:00 **Labor:** Tiger ersetzt Falter 2 (+0,0%). Neues Rezept: LONG MehrfachZeitrahmen(w=16), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.7 ATR, Ausstieg Sichern, 2x Hebel, 5 % Risiko je Trade, hoechstens 50 % gleichzeitig. Geschichte: Training +377,1%/Jahr, Pruefung 2025-26 +207,1%/Jahr.

- 2026-12-26 12:00 **Labor:** Falke ersetzt Hai 3 (-2,4%). Neues Rezept: LONG Momentum(l=47), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst, Stop 2.3 ATR, Ausstieg ohne, 3x Hebel, 5 % Risiko je Trade, hoechstens 50 % gleichzeitig. Geschichte: Training +542,0%/Jahr, Pruefung 2025-26 +232,1%/Jahr.

- 2026-12-26 12:00 **Labor:** Kobra ersetzt Kondor 2 (-2,7%). Neues Rezept: LONG MehrfachZeitrahmen(w=24), nur wenn auch VolaAusbruch(m=2.46) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.6 ATR, Ausstieg ohne, 2x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig. Geschichte: Training +240,3%/Jahr, Pruefung 2025-26 +320,0%/Jahr.

- 2026-12-26 12:00 **Labor:** Wolf ersetzt Steinadler 2 (-3,5%). Neues Rezept: LONG Momentum(l=64), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 2.7 ATR, Ausstieg Sichern2, 5x Hebel, 5 % Risiko je Trade, hoechstens 100 % gleichzeitig. Geschichte: Training +276,5%/Jahr, Pruefung 2025-26 +264,6%/Jahr.

- 2026-12-26 12:00 **Labor:** Orca 2 ersetzt Wildkatze 2 (-4,0%). Neues Rezept: LONG Volumen(f=3.07), nur wenn auch VolaAusbruch(m=1.71) zustimmt, 4-Std.-Kerzen, nur Phase auf, Pause bei extremer Angst oder fallendem Bitcoin, Stop 3.3 ATR, Ausstieg ohne, 5x Hebel, 8 % Risiko je Trade, hoechstens 100 % gleichzeitig. Geschichte: Training +482,5%/Jahr, Pruefung 2025-26 +413,6%/Jahr.

- 2026-12-26 12:00 **Labor:** Waran ersetzt Lemur (-4,2%). Neues Rezept: SHORT MehrfachZeitrahmen(w=10), 4-Std.-Kerzen, nur Phase ab, Stop 3.9 ATR, Ausstieg TP2R, 2x Hebel, 12 % Risiko je Trade, hoechstens 20 % gleichzeitig. Geschichte: Training +36,0%/Jahr, Pruefung 2025-26 +52,0%/Jahr.

- 2026-12-26 12:00 **Schatten-Check:** Die Long-Bots haben ohne Marktfilter (nur zur Probe, ohne Geld) 1024 Trades gemacht: 310 richtig, 714 falsch. Ohne Filter staenden sie 8,304 schlechter da - der Filter hat bisher geschuetzt.
