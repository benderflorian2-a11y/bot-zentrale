import sys, types; import os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import auswertung as aw
from ausstieg_test import variante, kennz
from strategien import v5
def mit_wiedereinstieg(name, art, p):
    m = variante(name, art, p); alt = m.ziel
    def ziel(s, z):
        if z.get("gestoppt") and all(s[-1] > sum(s[-n:]) / n for n in (50, 100, 200)) and s[-1] >= max(s[-20:]):
            z["gestoppt"], z["einstieg"] = False, None
        return alt(s, z)
    m.ziel = ziel; return m
for coin in ("BTC", "ETH"):
    k = aw.kerzen(coin + "USDT", fest=True); t = k["tage"][205:]
    for n, a, p in (("v5+WE", "none", None), ("Tr20+WE", "trail", .2), ("Tr25+WE", "trail", .25), ("ATR5+WE", "atr", 5)):
        m = mit_wiedereinstieg(n, a, p)
        w, _, _ = aw.backtest(m.ziel, k["schluss"], strategie=m, tief=k["tief"], oeffnung=k["open"])
        z = f"{coin} {n:<8}"
        for von, bis in (("2018-01-01", "2022-12-31"), ("2023-01-01", "2099")):
            idx = [i for i, d in enumerate(t) if von <= d.isoformat() <= bis]
            f, dd = kennz([w[i] for i in idx]); z += f" | {von[:4]}-: {f:5.2f}x DD {dd:5.0%}"
        print(z)
