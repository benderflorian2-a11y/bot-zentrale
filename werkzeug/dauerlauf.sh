#!/bin/bash
# Laeuft ~5 h 40 min: alle 20 Minuten Arena (+ faellige Hauptbot-Aufgaben), dann startet er sich selbst neu.
set -u
ENDE=$(( $(date +%s) + 340*60 ))
git config user.name "bot-zentrale"; git config user.email "bot-zentrale@users.noreply.github.com"
while [ "$(date +%s)" -lt "$ENDE" ]; do
  START=$(date +%s)
  git pull -q --rebase -X theirs origin main || git rebase --abort || true
  for A in $(python werkzeug/zeitplan.py); do
    (cd hauptbot && timeout 600 python -u trend_bot.py "$A" 2>&1 | tee -a lauf_ausgabe.txt)
  done
  timeout 900 python cloud_lauf.py || echo "Arena-Lauf fehlgeschlagen"
  # Labor-Ergebnis aelter als 26 Std.? Dann Labor anstossen (Reserve, falls der Zeitplan nicht startet)
  if python -c "import json,datetime as d,sys;v=json.load(open('labor_ergebnis.json'))['version'];sys.exit(0 if d.datetime.utcnow()-d.datetime.strptime(v,'%Y-%m-%d %H:%M')>d.timedelta(hours=26) else 1)" 2>/dev/null; then
    curl -s -X POST -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" \
      "https://api.github.com/repos/$GITHUB_REPOSITORY/actions/workflows/labor.yml/dispatches" -d '{"ref":"main"}' && echo "Labor angestossen"
  fi
  git add -A
  git diff --cached --quiet || git commit -qm "Arena-Lauf $(date -u +%Y-%m-%dT%H:%MZ)"
  for i in 1 2 3; do git pull -q --rebase -X ours origin main && git push -q && break; sleep 5; done
  REST=$(( 1200 - ($(date +%s) - START) ))
  [ "$REST" -gt 0 ] && sleep "$REST"
done
curl -s -X POST -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" \
  "https://api.github.com/repos/$GITHUB_REPOSITORY/actions/workflows/dauerlauf.yml/dispatches" -d '{"ref":"main"}' \
  && echo "Naechster Dauerlauf gestartet"
