"""Phase 8 - Entry Timer und Exit Planner: vor JEDEM Trade ein vollstaendiger, nachvollziehbarer Plan.

Der Plan enthaelt: Einstieg, Signalbestaetigung, Stop-Loss, Take-Profit, Positionsgroesse, Chance-Risiko,
erwartete Kosten, moeglichen Schlupf, maximales Geldrisiko, Teilverkaeufe, Ausstieg bei Signalverlust.

'Zu spaet'-Erkennung: Ist der Kurs seit dem Signal (Tagesschluss) schon mehr als max_jagd_atr x ATR
gestiegen, wird NICHT hinterhergelaufen - der Plan lautet 'warten'.
Take-Profit und Teilverkaeufe: nur wenn sie fuer die Strategie getestet sind. Die freigegebenen Strategien
steigen per Regel aus (z. B. unter dem 20-Tage-Schnitt); ein festes Kursziel ist NICHT getestet und wird
deshalb nicht gesetzt (Auftrag: dynamische/zusaetzliche Ausstiege nur mit nachgewiesenem Vorteil).
Das Kursziel im Plan ist nur eine Orientierung (2R) fuer das Chance-Risiko-Verhaeltnis.
"""
from dataclasses import dataclass, asdict, field

@dataclass
class Plan:
    symbol: str
    klasse: str
    strategie: str
    entscheidung: str                 # "kaufen" | "warten" | "kein_trade"
    gruende: list = field(default_factory=list)
    signal_kurs: float = 0.0          # Schluss, an dem das Signal entstand
    einstieg: float = 0.0             # erwarteter Ausfuehrungskurs (Ask + Schlupf)
    stop: float = 0.0
    orientierung_ziel: float = 0.0    # 2R - nur Orientierung, keine Order
    chance_risiko: float = 0.0
    menge: float = 0.0
    wert: float = 0.0                 # in Asset-Waehrung
    wert_eur: float = 0.0
    kosten_erwartet: float = 0.0      # Gebuehr + Schlupf Kauf und Verkauf, Asset-Waehrung
    risiko_geld_eur: float = 0.0      # Verlust bis Stop + Gap-Reserve + Kosten, in EUR
    teilverkaeufe: str = "keine (nicht getestet)"
    ausstieg_regel: str = ""
    daten: dict = field(default_factory=dict)   # welche Daten, Quelle, Alter

    def dict(self):
        return asdict(self)

def erstellen(asset, strategie_name, ausstieg_regel, signal_kurs, stop, atr, ask, kapital_eur, eur_je_einheit,
              risiko_prozent=0.25, gap_reserve_prozent=2.0, max_jagd_atr=0.5, daten=None):
    """eur_je_einheit: Wert von 1 Einheit Asset-Waehrung in EUR (z. B. 1/1.088 fuer USD)."""
    p = Plan(asset.symbol, asset.klasse, strategie_name, "kein_trade", signal_kurs=signal_kurs, stop=stop or 0.0,
             ausstieg_regel=ausstieg_regel, daten=daten or {})
    if not ask or ask <= 0:
        p.gruende.append("kein aktueller Kurs")
        return p
    p.einstieg = ask * (1 + asset.schlupf_prozent / 100)
    if not stop or stop >= p.einstieg:
        p.gruende.append("kein gueltiger Stop unter dem Einstieg")
        return p
    if atr and p.einstieg > signal_kurs + max_jagd_atr * atr:
        p.entscheidung = "warten"
        p.gruende.append(f"zu spaet: Kurs {p.einstieg:,.2f} schon {(p.einstieg - signal_kurs) / atr:.1f} ATR ueber dem "
                         f"Signal ({signal_kurs:,.2f}) - kein Hinterherlaufen")
        return p
    r = p.einstieg - stop
    p.orientierung_ziel = p.einstieg + 2 * r
    kosten_prozent = 2 * (asset.gebuehr_prozent + asset.schlupf_prozent)
    abstand = r / p.einstieg + gap_reserve_prozent / 100 + kosten_prozent / 100
    budget_eur = kapital_eur * risiko_prozent / 100
    # Fixgebuehren (2 x je Order) gehen voll ins Risiko: Positionswert so, dass Verlust + Fix <= Budget
    fix_eur = 2 * asset.gebuehr_fix * eur_je_einheit
    if fix_eur >= budget_eur:
        p.gruende.append(f"Fixgebuehren {fix_eur:.2f} EUR je Kauf+Verkauf sind groesser als das Risikobudget "
                         f"{budget_eur:.2f} EUR - Trade lohnt nicht")
        return p
    wert_eur = (budget_eur - fix_eur) / abstand
    wert = wert_eur / eur_je_einheit
    menge = int(wert / p.einstieg / asset.schritt) * asset.schritt
    if menge <= 0 or menge * p.einstieg < asset.min_order:
        p.gruende.append(f"Position zu klein: Risikobudget erlaubt {wert:.2f} {asset.waehrung}, "
                         f"Mindestorder/Schritt {asset.min_order}/{asset.schritt}")
        return p
    p.menge, p.wert = menge, menge * p.einstieg
    p.wert_eur = p.wert * eur_je_einheit
    p.kosten_erwartet = p.wert * kosten_prozent / 100 + 2 * asset.gebuehr_fix
    p.risiko_geld_eur = p.wert_eur * (r / p.einstieg + gap_reserve_prozent / 100) + p.kosten_erwartet * eur_je_einheit
    p.chance_risiko = (p.orientierung_ziel - p.einstieg - p.kosten_erwartet / menge) / (r + p.kosten_erwartet / menge)
    if p.kosten_erwartet / p.wert > 0.02:
        p.gruende.append(f"Kosten {p.kosten_erwartet / p.wert:.1%} des Positionswerts - zu teuer")
        return p
    p.entscheidung = "kaufen"
    return p
