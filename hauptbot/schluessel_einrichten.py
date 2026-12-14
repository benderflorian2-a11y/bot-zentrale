"""
Legt Zugangsdaten verschluesselt in den Windows-Tresor (Anmeldeinformationsverwaltung).
Sie stehen danach in keiner Datei und nicht im Code.
  python schluessel_einrichten.py            -> Binance (API-Key + Secret)
  python schluessel_einrichten.py testnetz   -> Binance-Testnetz (Spielgeld, https://testnet.binance.vision)
  python schluessel_einrichten.py messari    -> Blockworks/Messari API-Key
  python schluessel_einrichten.py finviz     -> Finviz-Elite-Token
  python schluessel_einrichten.py myfxbook   -> Myfxbook E-Mail + Passwort
  python schluessel_einrichten.py finnhub | alphavantage | fred   -> kostenlose Nachrichten-/Termin-Schluessel
  python schluessel_einrichten.py github     -> GitHub-Token fuer die Live-Seite (nur Repo bot-zentrale)
"""
import getpass, sys
import keyring

ZIELE = {"binance": ("trendbot", ["api_key", "api_secret"]),
         "testnetz": ("trendbot-testnetz", ["api_key", "api_secret"]),
         "messari": ("trendbot-messari", ["api_key"]),
         "finviz": ("trendbot-finviz", ["auth_token"]),
         "myfxbook": ("trendbot-myfxbook", ["email", "passwort"]),
         "finnhub": ("trendbot-finnhub", ["api_key"]),
         "alphavantage": ("trendbot-alphavantage", ["api_key"]),
         "fred": ("trendbot-fred", ["api_key"]),
         "github": ("trendbot-github", ["token"])}

ziel = sys.argv[1] if len(sys.argv) > 1 else "binance"
dienst, namen = ZIELE[ziel]
print(f"Zugangsdaten fuer {ziel} einrichten (Eingabe wird nicht angezeigt).")
if ziel == "binance":
    print("WICHTIG: Bei Binance nur 'Spot-Handel' erlauben, NIEMALS 'Abhebungen'.\n")
werte = {n: getpass.getpass(f"{n}: ").strip() for n in namen}
if not all(werte.values()):
    print("Abgebrochen - alle Felder muessen ausgefuellt sein.")
else:
    for n, w in werte.items():
        keyring.set_password(dienst, n, w)
    print(f"Gespeichert. Zum Loeschen: Windows > Anmeldeinformationsverwaltung > '{dienst}'.")
