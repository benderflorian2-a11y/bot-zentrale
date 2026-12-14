"""Laedt uebersicht.html als index.html in das eigene GitHub-Repo (GitHub Pages) -> fester Link fuers Handy.
Nur diese eine Datei; das Token liegt im Windows-Tresor (schluessel_einrichten.py github), nie in einer Datei.
Fehlt Token oder Repo-Name, passiert nichts. Fehler werden nur gemeldet, der Bot laeuft normal weiter."""
import base64, os
import requests

API = "https://api.github.com"

def token():
    try:
        import keyring
        return keyring.get_password("trendbot-github", "token")
    except Exception:
        return None

def hochladen(pfad, repo, tok, sitzung=requests):
    """repo: 'besitzer/name'. Rueckgabe: Link der Seite."""
    kopf = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"}
    url = f"{API}/repos/{repo}/contents/index.html"
    r = sitzung.get(url, headers=kopf, timeout=30)
    sha = r.json().get("sha") if r.status_code == 200 else None
    with open(pfad, "rb") as f:
        inhalt = base64.b64encode(f.read()).decode()
    daten = {"message": "Uebersicht aktualisiert", "content": inhalt, **({"sha": sha} if sha else {})}
    r = sitzung.put(url, headers=kopf, json=daten, timeout=30)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"GitHub-Upload fehlgeschlagen: HTTP {r.status_code} {r.text[:150]}")
    p = sitzung.get(f"{API}/repos/{repo}/pages", headers=kopf, timeout=30)
    if p.status_code == 404:                                   # GitHub Pages beim ersten Mal einschalten
        sitzung.post(f"{API}/repos/{repo}/pages", headers=kopf, timeout=30,
                     json={"source": {"branch": "main", "path": "/"}})
    besitzer, name = repo.split("/")
    return f"https://{besitzer.lower()}.github.io/{name}/"
