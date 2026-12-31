#!/bin/bash
# Telegram bildirimi gönderir: bash notify.sh "mesaj"
# TG_TOKEN / TG_CHAT_ID secret'ları yoksa sessizce geçer (hata vermez).
[ -z "$TG_TOKEN" ] && exit 0
[ -z "$TG_CHAT_ID" ] && exit 0
curl -s -m 15 -X POST "https://api.telegram.org/bot${TG_TOKEN}/sendMessage" \
  -d chat_id="$TG_CHAT_ID" -d text="$1" >/dev/null 2>&1 || true
