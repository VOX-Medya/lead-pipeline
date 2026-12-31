#!/bin/bash
# Kendi kendine büyüyen toplama döngüsü.
# Her tur: limitleri artır -> topla -> girdi üret -> değiştiyse Actions'ı
# tetikle -> sonuçları indir -> birleştir -> şifrele -> bekle -> tekrar.
# Tur sayısı data/.cycle dosyasında tutulur; kaldığı yerden devam eder.
cd "$(dirname "$0")"
PY=.venv/bin/python
CYCLE_FILE=data/.cycle
N=$(cat "$CYCLE_FILE" 2>/dev/null || echo 0)

while true; do
  N=$((N+1)); echo "$N" > "$CYCLE_FILE"
  LIMIT=$((300 + N*100)); [ "$LIMIT" -gt 800 ] && LIMIT=800
  MAXF=$((1500 + N*500)); [ "$MAXF" -gt 5000 ] && MAXF=5000
  ORGLIM=$((150 + N*50)); [ "$ORGLIM" -gt 400 ] && ORGLIM=400
  echo "=== TUR $N başladı: freelance $LIMIT/kent (max $MAXF takipçi), org $ORGLIM ==="
  echo "TUR $N başladı: $(date)" >> data/waves.log

  "$PY" github_collect.py --limit "$LIMIT" --max-followers "$MAXF" >> data/waves.log 2>&1 || true
  "$PY" github_orgs.py --limit "$ORGLIM" --country-limit "$ORGLIM" >> data/waves.log 2>&1 || true
  "$PY" dan_scrape.py >> data/waves.log 2>&1 || true

  "$PY" build_inputs.py >> data/waves.log 2>&1 || true

  # Girdiler değiştiyse repo'ya gönder ve Actions site taramasını tetikle
  if ! git diff --quiet -- inputs/ 2>/dev/null; then
    git add inputs/
    git -c user.name="mehmetaksoydev" -c user.email="mehmetaksoydev@users.noreply.github.com" \
      commit -q -m "inputs: tur $N" || true
    git push -q origin main || true
    if ! gh run list --workflow=site_scrape.yml --status in_progress 2>/dev/null | grep -q .; then
      gh workflow run site_scrape.yml || true
      sleep 30
      RUN=$(gh run list --workflow=site_scrape.yml --limit 1 --json databaseId -q '.[0].databaseId' 2>/dev/null || true)
      if [ -n "$RUN" ]; then
        gh run watch "$RUN" --exit-status --interval 120 >/dev/null 2>&1 || true
        gh run download "$RUN" --dir data/emails >/dev/null 2>&1 || true
        for f in data/emails/agencies-*/agencies_*.csv; do
          [ -f "$f" ] && cp "$f" "data/emails/$(basename "$f")"
        done
      fi
    fi
  fi

  "$PY" merge.py >> data/waves.log 2>&1 || true
  ./encrypt_archive.sh >> data/waves.log 2>&1 || true

  echo "TUR $N bitti: $(date); 6 saat bekleniyor..." >> data/waves.log
  sleep 21600
done
