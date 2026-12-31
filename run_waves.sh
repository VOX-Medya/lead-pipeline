#!/bin/bash
# Dalgaları sırayla koşan orkestratör (5-6 günlük plan).
# Her script kaldığı yerden devam eder; tekrar çalıştırılabilir.
set -e
cd "$(dirname "$0")"
PY=.venv/bin/python

echo "=== DALGA 1/3: freelance 500/kent + org 300/kent + DAN ==="
$PY github_collect.py --limit 500 --max-followers 3000 >> data/waves.log 2>&1
$PY github_orgs.py --limit 300 --country-limit 400 >> data/waves.log 2>&1
$PY dan_scrape.py >> data/waves.log 2>&1

echo "=== girdiler yeniden üretiliyor ==="
$PY build_inputs.py

echo "=== DALGA 2/3: freelance yeni kentler 400 + org 400 ==="
$PY github_collect.py --limit 400 --max-followers 3000 >> data/waves.log 2>&1
$PY github_orgs.py --limit 400 --country-limit 500 >> data/waves.log 2>&1

echo "=== girdiler yeniden üretiliyor ==="
$PY build_inputs.py

echo "BİTTİ. Artifact'ları indirip merge.py çalıştırın."
