"""Nachrichten- und Terminquellen. Nur offizielle Schnittstellen und RSS-Feeds, keine Webseiten-Auswertung.
Kostenlose Quellen; Finnhub, Alpha Vantage und FRED brauchen einen kostenlosen eigenen Schluessel."""
import datetime as dt, email.utils, xml.etree.ElementTree as ET
import requests
from .meldung import Meldung, jetzt

ATOM = "{http://www.w3.org/2005/Atom}"

# Feed-Liste (einstellbar). Stufe 1 = Primaerquelle, 2 = Fachmedium.
RSS_STANDARD = [
    {"name": "fed", "url": "https://www.federalreserve.gov/feeds/press_all.xml", "stufe": 1},
    {"name": "ezb", "url": "https://www.ecb.europa.eu/rss/press.html", "stufe": 1},
    {"name": "sec", "url": "https://www.sec.gov/news/pressreleases.rss", "stufe": 1},
    {"name": "coindesk", "url": "https://www.coindesk.com/arc/outboundfeeds/rss/", "stufe": 2},
    {"name": "cointelegraph", "url": "https://cointelegraph.com/rss", "stufe": 2},
    {"name": "tagesschau-wirtschaft", "url": "https://www.tagesschau.de/wirtschaft/index~rss2.xml", "stufe": 2},
]

# FOMC-Zinsentscheide laut Fed-Pressemitteilung vom 12.11.2026 (2. Sitzungstag, 14:00 Uhr New York).
# Der 27.10.2027 hat laut Fed KEINEN Zinsentscheid. Vor Ablauf von 2027 aktualisieren.
FOMC_ENTSCHEIDE = ["2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28",
                   "2027-09-15", "2027-11-17", "2028-01-26"]
# FRED-Veroeffentlichungen: 10 = Verbraucherpreise (CPI), 50 = Arbeitsmarktbericht; beide 8:30 Uhr New York.
FRED_TERMINE = {10: ("US-Verbraucherpreise (CPI)", "08:30"), 50: ("US-Arbeitsmarktbericht", "08:30")}

class QuellenFehler(Exception):
    pass

def _ny_nach_utc(datum, uhrzeit):
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo("America/New_York")
    except Exception:            # ohne Zeitzonendaten: Sommerzeit nicht beruecksichtigt (Fenster ist gross genug)
        tz = dt.timezone(dt.timedelta(hours=-5))
    t = dt.datetime.fromisoformat(f"{datum}T{uhrzeit}").replace(tzinfo=tz)
    return t.astimezone(dt.timezone.utc).isoformat()

def _zeit_rfc822(text):
    try:
        t = email.utils.parsedate_to_datetime(text)
        return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc).isoformat()
    except (TypeError, ValueError):
        return None

def _get(url, holen=None, **kw):
    holen = holen or requests.get
    try:
        r = holen(url, timeout=20, **kw)
    except requests.RequestException as x:
        raise QuellenFehler(f"nicht erreichbar: {x}")
    if r.status_code == 429:
        raise QuellenFehler("Ratenlimit des Anbieters (429)")
    if r.status_code != 200:
        raise QuellenFehler(f"HTTP {r.status_code}")
    return r

def rss(feed, holen=None, user_agent="TrendBot"):
    r = _get(feed["url"], holen, headers={"User-Agent": user_agent})
    try:
        wurzel = ET.fromstring(r.content)
    except ET.ParseError as x:
        raise QuellenFehler(f"Feed nicht lesbar: {x}")
    out = []
    for it in wurzel.iter("item"):
        out.append(Meldung(feed["name"], feed["stufe"], it.findtext("title") or "", it.findtext("link") or "",
                           _zeit_rfc822(it.findtext("pubDate"))))
    for it in wurzel.iter(ATOM + "entry"):
        link = it.find(ATOM + "link")
        out.append(Meldung(feed["name"], feed["stufe"], it.findtext(ATOM + "title") or "",
                           link.get("href", "") if link is not None else "", it.findtext(ATOM + "updated")))
    return out

def finnhub(schluessel, holen=None):
    r = _get("https://finnhub.io/api/v1/news", holen, params={"category": "crypto", "token": schluessel})
    return [Meldung("finnhub:" + (n.get("source") or "?"), 2, n.get("headline", ""), n.get("url", ""),
                    dt.datetime.fromtimestamp(n["datetime"], dt.timezone.utc).isoformat() if n.get("datetime") else None,
                    text=n.get("summary", "")) for n in r.json()]

def alphavantage(schluessel, holen=None):
    a = _get("https://www.alphavantage.co/query", holen,
             params={"function": "NEWS_SENTIMENT", "tickers": "CRYPTO:BTC", "apikey": schluessel}).json()
    if "feed" not in a:
        raise QuellenFehler(f"keine Daten: {str(a)[:120]}")      # z. B. Hinweis auf erreichtes Tageslimit
    out = []
    for n in a["feed"]:
        t = n.get("time_published")
        zeit = dt.datetime.strptime(t, "%Y%m%dT%H%M%S").replace(tzinfo=dt.timezone.utc).isoformat() if t else None
        m = Meldung("alphavantage:" + (n.get("source") or "?"), 3, n.get("title", ""), n.get("url", ""), zeit,
                    text=n.get("summary", ""))
        out.append(m)
    return out

def edgar(cik_liste, user_agent, holen=None, tage=3):
    """Neue Pflichtmeldungen (8-K, S-1, ...) ausgewaehlter Unternehmen/ETFs. SEC verlangt einen User-Agent mit Kontakt."""
    out, grenze = [], (jetzt() - dt.timedelta(days=tage)).date().isoformat()
    for cik in cik_liste:
        a = _get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", holen,
                 headers={"User-Agent": user_agent}).json()
        f = a.get("filings", {}).get("recent", {})
        for form, datum, zeit, nr, dok in zip(f.get("form", []), f.get("filingDate", []),
                                              f.get("acceptanceDateTime", []), f.get("accessionNumber", []),
                                              f.get("primaryDocument", [])):
            if datum >= grenze:
                url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{nr.replace('-', '')}/{dok}"
                out.append(Meldung("sec-edgar", 1, f"{a.get('name', cik)}: {form} eingereicht", url,
                                   (zeit.replace("Z", "+00:00") if zeit else None), text="bitcoin etf filing"))
    return out

def termine(fred_schluessel=None, holen=None):
    """Bevorstehende wichtige Termine: FOMC (fest hinterlegt) + CPI/Arbeitsmarkt (FRED, wenn Schluessel)."""
    out = [{"name": "FOMC-Zinsentscheid", "zeit": _ny_nach_utc(d, "14:00"), "quelle": "federalreserve.gov",
            "wichtigkeit": "hoch"} for d in FOMC_ENTSCHEIDE]
    if fred_schluessel:
        for rid, (name, uhr) in FRED_TERMINE.items():
            a = _get("https://api.stlouisfed.org/fred/release/dates", holen, params={
                "release_id": rid, "api_key": fred_schluessel, "file_type": "json", "sort_order": "desc",
                "include_release_dates_with_no_data": "true", "limit": 24}).json()
            for d in a.get("release_dates", []):
                out.append({"name": name, "zeit": _ny_nach_utc(d["date"], uhr), "quelle": "FRED", "wichtigkeit": "hoch"})
    return out
