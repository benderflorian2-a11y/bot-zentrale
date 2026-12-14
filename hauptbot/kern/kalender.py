"""Boersenkalender: Handelszeiten, Feiertage, verkuerzte Tage, Zeitzonen.
Markt "US" = NYSE und Nasdaq (gleicher Kalender). Quellen: NYSE-Feiertage 2026/2027 (offiziell, NYSE; uebernommen aus day-trader-skill check.py),
Xetra-Feiertage 2026 (Deutsche Boerse, offiziell), Xetra 2027 nach den festen Regeln (Neujahr, Karfreitag,
Ostermontag, 1. Mai, 24./25./26./31.12.) - VORLAEUFIG, bis die Deutsche Boerse den Kalender veroeffentlicht.
Fuer ein Jahr ohne Kalenderdaten gilt die Boerse als GESCHLOSSEN (lieber nicht handeln als falsch handeln)."""
import datetime as dt
from zoneinfo import ZoneInfo

MAERKTE = {
    "KRYPTO": {"zone": "UTC", "rund_um_die_uhr": True},
    "US": {"zone": "America/New_York", "auf": dt.time(9, 30), "zu": dt.time(16, 0), "frueh_zu": dt.time(13, 0),
             "feiertage": {
                 "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03",
                 "2026-09-07", "2026-11-26", "2026-12-25",
                 "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05",
                 "2027-09-06", "2027-11-25", "2027-12-24"},
             "frueh": {"2026-11-27", "2026-12-24", "2027-11-26"},
             "jahre": {2026, 2027}, "vorlaeufig": set()},
    "XETRA": {"zone": "Europe/Berlin", "auf": dt.time(9, 0), "zu": dt.time(17, 30), "frueh_zu": None,
              "feiertage": {
                  "2026-01-01", "2026-04-03", "2026-04-06", "2026-05-01", "2026-12-24", "2026-12-25", "2026-12-31",
                  "2027-01-01", "2027-03-26", "2027-03-29", "2027-12-24", "2027-12-31"},
              "frueh": set(), "jahre": {2026, 2027}, "vorlaeufig": {2027}},
}

def _utc(t):
    if t is None:
        return dt.datetime.now(dt.timezone.utc)
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)

def zone(markt):
    return ZoneInfo(MAERKTE[markt]["zone"])

def status(markt, t=None):
    """(offen, grund, schliesst_utc). Unbekannter Markt oder Jahr ohne Kalender -> geschlossen."""
    if markt not in MAERKTE:
        return False, f"unbekannter Markt {markt}", None
    m = MAERKTE[markt]
    t = _utc(t)
    if m.get("rund_um_die_uhr"):
        return True, "24/7", None
    lokal = t.astimezone(zone(markt))
    tag = lokal.date()
    if tag.year not in m["jahre"]:
        return False, f"kein Boersenkalender fuer {tag.year} ({markt}) - Handel gesperrt", None
    if tag.weekday() >= 5:
        return False, "Wochenende", None
    if tag.isoformat() in m["feiertage"]:
        return False, "Boersenfeiertag" + (" (Kalender vorlaeufig)" if tag.year in m["vorlaeufig"] else ""), None
    zu = m["frueh_zu"] if tag.isoformat() in m["frueh"] else m["zu"]
    if not (m["auf"] <= lokal.time() < zu):
        return False, f"ausserhalb der Handelszeit ({m['auf']:%H:%M}-{zu:%H:%M} {m['zone']})", None
    schliesst = dt.datetime.combine(tag, zu, zone(markt)).astimezone(dt.timezone.utc)
    return True, "geoeffnet" + (" (verkuerzter Tag)" if zu != m["zu"] else ""), schliesst

def offen(markt, t=None):
    return status(markt, t)[0]

def handelstag(markt, tag):
    """True, wenn an diesem Datum (lokal) gehandelt wird. Jahr ohne Kalender -> False."""
    m = MAERKTE[markt]
    if m.get("rund_um_die_uhr"):
        return True
    return tag.year in m["jahre"] and tag.weekday() < 5 and tag.isoformat() not in m["feiertage"]
