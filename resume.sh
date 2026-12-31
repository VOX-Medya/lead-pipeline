#!/bin/bash
# Yeniden başlatma sonrası: tüm toplayıcıları kaldığı yerden devam ettirir.
# (done dosyaları sayesinde işlenmiş kayıtlar tekrarlanmaz; aynı limitlerle çağrılır)
cd "$(dirname "$0")"
PY=.venv/bin/python

nohup "$PY" github_collect.py --limit 200 > data/github/run.log 2>&1 &
echo "freelance toplayıcı başladı (PID $!)"
nohup "$PY" github_orgs.py --limit 100 > data/github/orgs_run.log 2>&1 &
echo "org toplayıcı başladı (PID $!)"
nohup "$PY" dan_scrape.py > data/dan_run.log 2>&1 &
echo "DAN toplayıcı başladı (PID $!)"

echo "Hepsi arka planda. İlerleme: tail -f data/github/run.log"
