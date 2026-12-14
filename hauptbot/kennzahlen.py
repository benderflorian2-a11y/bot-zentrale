"""Kennzahlen fuer Backtest und echten Bot."""
import math

def kennzahlen(werte, anteile, gebuehren_usdt=None):
    """werte: Kontostand pro Tag, anteile: Anteil im Coin pro Tag (gleich lang)."""
    r = [werte[i] / werte[i - 1] - 1 for i in range(1, len(werte))]
    jahre = max(len(werte) / 365, 1 / 365)
    gesamt = werte[-1] / werte[0] - 1
    mittel = sum(r) / len(r) if r else 0
    sd = math.sqrt(sum((x - mittel) ** 2 for x in r) / (len(r) - 1)) if len(r) > 1 else 0
    sd_runter = math.sqrt(sum(min(x, 0) ** 2 for x in r) / len(r)) if r else 0
    hoch, mdd = werte[0], 0.0
    for v in werte:
        hoch = max(hoch, v); mdd = min(mdd, v / hoch - 1)

    trades, start = [], None
    for i in range(1, len(anteile)):
        if anteile[i - 1] == 0 and anteile[i] > 0:
            start = werte[i - 1]
        if anteile[i - 1] > 0 and anteile[i] == 0 and start:
            trades.append(werte[i] / start - 1); start = None
    gew = [t for t in trades if t > 0]
    verl = [t for t in trades if t <= 0]
    avg_verl = abs(sum(verl) / len(verl)) if verl else 0
    exp = sum(trades) / len(trades) if trades else 0
    k = {
        "Gesamtergebnis": f"{gesamt:+.0%}",
        "Rendite pro Jahr": f"{(werte[-1] / werte[0]) ** (1 / jahre) - 1:+.1%}" if len(werte) >= 90 else "erst ab 90 Tagen",
        "Abgeschlossene Trades": len(trades),
        "Win Rate": f"{len(gew) / len(trades):.0%}" if trades else "-",
        "Durchschn. Gewinn je Trade": f"{sum(gew) / len(gew):+.1%}" if gew else "-",
        "Durchschn. Verlust je Trade": f"{-avg_verl:+.1%}" if verl else "-",
        "Profit Factor": f"{sum(gew) / abs(sum(verl)):.2f}" if verl and sum(verl) else "-",
        "Expectancy je Trade": f"{exp:+.1%}" if trades else "-",
        "Average R (1R = Durchschn.-Verlust)": f"{exp / avg_verl:+.2f} R" if avg_verl else "-",
        "Sharpe Ratio": f"{mittel / sd * math.sqrt(365):.2f}" if sd else "-",
        "Sortino Ratio": f"{mittel / sd_runter * math.sqrt(365):.2f}" if sd_runter else "-",
        "Max Drawdown": f"{mdd:.0%}",
        "Recovery Factor": f"{gesamt / abs(mdd):.2f}" if mdd else "-",
    }
    if gebuehren_usdt is not None:
        gewinn = werte[-1] - werte[0]
        k["Gebuehren gesamt"] = f"{gebuehren_usdt:.2f} USDT"
        k["Gebuehren im Verhaeltnis zum Gewinn"] = f"{gebuehren_usdt / gewinn:.0%}" if gewinn > 0 else "Gewinn <= 0"
    return k

def text(titel, k):
    return f"=== {titel} ===\n" + "\n".join(f"  {n:<38}{w}" for n, w in k.items())
