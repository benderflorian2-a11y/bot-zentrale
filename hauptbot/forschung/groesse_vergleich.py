"""Positionsgroesse: alt (feste 8 %) vs neu (echter Abstand zum Stop) bei der Risiko-Positionsgroesse, v5, 0,25 % Risiko."""
import sys; import os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import auswertung as aw
from strategien import v5
def lauf(k, neu, risiko=0.0025, gap=0.02):
    s, tief, op = k["schluss"], k["tief"], k["open"]
    konto, anteil, z, werte = 1.0, 0.0, {}, []
    for i in range(205, len(s)):
        sp = v5.stoppreis(z) if anteil > 0 else None
        if sp and tief[i] <= sp:
            fill = min(sp, op[i]) * 0.9995
            konto *= 1 + anteil * (fill / s[i - 1] - 1); konto -= konto * anteil * 0.0015; anteil = 0
            v5.gestoppt(z); werte.append(konto); continue
        konto *= 1 + anteil * (s[i] / s[i - 1] - 1)
        ziel, _ = v5.ziel(s[i - 205:i], z)
        sp2 = v5.stoppreis(z); p = s[i - 1]
        abstand = max(0.08, (p - sp2) / p) if (neu and (neu == "alle" or anteil == 0) and sp2 and sp2 < p) else 0.08
        ziel *= risiko / (abstand + gap)
        if abs(ziel - anteil) >= 0.1 * risiko / 0.10 or (ziel == 0 and anteil > 0):
            konto -= konto * abs(ziel - anteil) * 0.0015; anteil = ziel
        werte.append(konto)
    hoch, dd = werte[0], 0
    for x in werte: hoch = max(hoch, x); dd = min(dd, x / hoch - 1)
    return werte[-1] - 1, dd
for c in ("BTC", "ETH"):
    k = aw.kerzen(c + "USDT")
    for neu, name in ((False, "alt (8 % fest)"), ("neue", "neu: echter Abstand nur neue Position (eingebaut)"),
                      ("alle", "verworfen: echter Abstand auch fuer Nachkaeufe")):
        g, dd = lauf(k, neu); print(c, f"{name:<52} {g:+.2%}  MaxMinus {dd:+.2%}")
