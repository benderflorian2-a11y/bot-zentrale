"""Exit-Varianten fuer v5 testen (Break-even, Trailing, ATR) mit dem Bot-Backtest."""
import sys, types; import os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import auswertung as aw
from strategien import v5

def variante(name, art, param=None):
    m = types.SimpleNamespace(VERSION=name, STOP_PROZENT=0.08)
    def ziel(schluss, z):
        a, g = v5.ziel(schluss, z)
        if z.get("einstieg") and a > 0:
            z["hoch"] = max(z.get("hoch") or schluss[-1], schluss[-1])
            tr = [abs(b - a_) for a_, b in zip(schluss[-15:], schluss[-14:])]
            z["atr"] = sum(tr) / len(tr)
        else:
            z["hoch"] = None
        return a, g
    def stoppreis(z):
        sp = v5.stoppreis(z)
        if sp is None or not z.get("hoch"):
            return sp
        e, h = z["einstieg"], z["hoch"]
        if art == "be" and h >= e * (1 + param):
            sp = max(sp, e * 1.003)
        if art == "trail":
            sp = max(sp, h * (1 - param))
        if art == "atr":
            sp = max(sp, h - param * z["atr"])
        return sp
    def gestoppt(z):
        v5.gestoppt(z); z["hoch"] = None
    m.ziel, m.stoppreis, m.gestoppt = ziel, stoppreis, gestoppt
    return m

def kennz(w):
    hoch, dd = w[0], 0
    for x in w:
        hoch = max(hoch, x); dd = min(dd, x / hoch - 1)
    return w[-1] / w[0], dd

if __name__ == "__main__":
    varis = [("v5", "none", None), ("BE+10%", "be", .10), ("BE+20%", "be", .20), ("Trail15", "trail", .15),
             ("Trail20", "trail", .20), ("Trail25", "trail", .25), ("ATR3", "atr", 3), ("ATR5", "atr", 5)]
    for coin in ("BTC", "ETH"):
        k = aw.kerzen(coin + "USDT", fest=True)
        t = k["tage"][205:]
        print(f"\n{coin}")
        for n, a, p in varis:
            m = variante(n, a, p)
            w, ant, _ = aw.backtest(m.ziel, k["schluss"], strategie=m, tief=k["tief"], oeffnung=k["open"])
            zeile = f"  {n:<8}"
            for von, bis in (("2018-01-01", "2022-12-31"), ("2023-01-01", "2099")):
                idx = [i for i, d in enumerate(t) if von <= d.isoformat() <= bis]
                f, dd = kennz([w[i] for i in idx])
                zeile += f" | {von[:4]}-: {f:5.2f}x DD {dd:5.0%}"
            f, dd = kennz(w); zeile += f" | gesamt {f:6.1f}x DD {dd:4.0%}"
            print(zeile)
