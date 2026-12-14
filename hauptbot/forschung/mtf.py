import sys, types; import os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import auswertung as aw
from ausstieg_test import kennz
from strategien import v5
def mtf(wochen):
    m = types.SimpleNamespace(STOP_PROZENT=.08, stoppreis=v5.stoppreis, gestoppt=v5.gestoppt)
    def ziel(s, z):
        hatte = bool(z.get("einstieg"))
        a, g = v5.ziel(s, z)
        wo = s[::-7][:wochen][::-1]   # Wochenschluesse (rueckwaerts in 7er-Schritten)
        if a > 0 and not hatte and s[-1] < sum(wo) / len(wo):
            z["einstieg"] = None; return 0.0, "Wochentrend fehlt"
        return a, g
    m.ziel = ziel; return m
for coin in ("BTC", "ETH"):
    k = aw.kerzen(coin + "USDT", fest=True); t = k["tage"][205:]
    for wo in (10, 20, 26):
        m = mtf(wo)
        w, _, _ = aw.backtest(m.ziel, k["schluss"], strategie=m, tief=k["tief"], oeffnung=k["open"])
        z = f"{coin} Woche>SMA{wo:<3}"
        for von, bis in (("2018-01-01", "2022-12-31"), ("2023-01-01", "2099")):
            idx = [i for i, d in enumerate(t) if von <= d.isoformat() <= bis]
            f, dd = kennz([w[i] for i in idx]); z += f" | {von[:4]}-: {f:5.2f}x DD {dd:5.0%}"
        print(z)
