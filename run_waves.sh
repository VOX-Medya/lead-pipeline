#!/bin/bash
# Dalgaları sırayla koşan orkestratör (200 bin hedef planı).
# Her script kaldığı yerden devam eder; tekrar çalıştırılabilir.
set -e
cd "$(dirname "$0")"
PY=.venv/bin/python

echo "=== DALGA 1: freelance 200/kent + org 100/kent + DAN ==="
$PY github_collect.py --limit 200 --max-followers 1000 >> data/waves.log 2>&1
$PY github_orgs.py --limit 100 --country-limit 150 >> data/waves.log 2>&1
$PY dan_scrape.py >> data/waves.log 2>&1
$PY build_inputs.py

echo "=== DALGA 2: freelance 400/kent + ülke sorguları + org 200 ==="
$PY github_collect.py --limit 400 --max-followers 3000 --country-limit 500 >> data/waves.log 2>&1
$PY github_orgs.py --limit 200 --country-limit 400 >> data/waves.log 2>&1
$PY build_inputs.py

echo "=== DALGA 3: freelance 600/kent + org 300 ==="
$PY github_collect.py --limit 600 --max-followers 5000 --country-limit 800 >> data/waves.log 2>&1
$PY github_orgs.py --limit 300 --country-limit 500 >> data/waves.log 2>&1
$PY build_inputs.py

echo "=== DALGA 4 (varsa kota): freelance 800/kent + org 400 ==="
$PY github_collect.py --limit 800 --max-followers 8000 --country-limit 1000 >> data/waves.log 2>&1
$PY github_orgs.py --limit 400 --country-limit 600 >> data/waves.log 2>&1
$PY build_inputs.py

echo "BİTTİ. Artifact'ları indirip merge.py çalıştırın."
