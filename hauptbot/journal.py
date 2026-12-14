"""Trade-Tagebuch und Kontoverlauf (CSV-Dateien, mit Excel lesbar)."""
import os, datetime as dt

TRADE_KOPF = "zeit;modus;version;seite;menge;preis_erwartet;preis_ausgefuehrt;wert_usdt;gebuehr_usdt;status;grund\n"
VERLAUF_KOPF = "datum;konto_usdt;anteil_coin;version\n"

def _anhaengen(pfad, kopf, zeile):
    neu = not os.path.exists(pfad)
    with open(pfad, "a", encoding="utf-8") as f:
        if neu:
            f.write(kopf)
        f.write(zeile)

def trade(pfad, modus, version, seite, ergebnis, erwartet, grund):
    _anhaengen(pfad, TRADE_KOPF,
               f"{dt.datetime.now():%Y-%m-%d %H:%M};{modus};{version};{seite};{ergebnis['menge']:.8f};"
               f"{erwartet:.2f};{ergebnis['preis']:.2f};{ergebnis['wert_usdt']:.2f};"
               f"{ergebnis['gebuehr_usdt']:.4f};{ergebnis['status']};{grund}\n")

def verlauf(pfad, wert, anteil, version):
    heute = dt.date.today().isoformat()
    if os.path.exists(pfad):
        with open(pfad, encoding="utf-8") as f:
            if any(z.startswith(heute) for z in f):
                return                                  # nur ein Eintrag pro Tag
    _anhaengen(pfad, VERLAUF_KOPF, f"{heute};{wert:.2f};{anteil:.3f};{version}\n")

ENTSCHEIDUNG_KOPF = "zeit;modus;version;preis;ziel_anteil;ist_anteil;signal;aktion;begruendung\n"

def entscheidung(pfad, modus, version, preis, ziel, ist, signal, aktion, begruendung):
    """Protokolliert JEDE Entscheidung - auch NO TRADE - nachvollziehbar mit Begruendung."""
    _anhaengen(pfad, ENTSCHEIDUNG_KOPF,
               f"{dt.datetime.now():%Y-%m-%d %H:%M};{modus};{version};{preis:.2f};{ziel:.3f};{ist:.3f};"
               f"{signal};{aktion};{begruendung}\n")

def lies(pfad):
    if not os.path.exists(pfad):
        return []
    with open(pfad, encoding="utf-8") as f:
        zeilen = [z.rstrip("\n").split(";") for z in f if z.strip()]
    kopf = zeilen[0]
    return [dict(zip(kopf, z)) for z in zeilen[1:]]
