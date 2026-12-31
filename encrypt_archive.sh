#!/bin/bash
# Toplanan e-posta listelerini şifreli arşive koyar (AES-256).
# Şifre macOS Keychain'de tutulur; sohbete, dosyaya, repoya asla yazılmaz.
set -e
cd "$(dirname "$0")"
SERVICE="lead-pipeline-archive"
ACCOUNT="owner"

KEY=$(security find-generic-password -s "$SERVICE" -a "$ACCOUNT" -w 2>/dev/null || true)
if [ -z "$KEY" ]; then
  KEY=$(openssl rand -base64 32)
  security add-generic-password -s "$SERVICE" -a "$ACCOUNT" -w "$KEY" -U
  echo "Yeni arşiv şifresi üretildi ve Keychain'e kaydedildi."
fi

mkdir -p archive
TS=$(date +%Y%m%d_%H%M%S)
TARBALL="archive/emails_${TS}.tar.gz"
tar -czf "$TARBALL" data/final data/emails 2>/dev/null || true
if [ ! -s "$TARBALL" ]; then
  rm -f "$TARBALL"
  echo "Arşivlenecek veri yok."
  exit 0
fi
openssl enc -aes-256-cbc -pbkdf2 -salt -pass pass:"$KEY" -in "$TARBALL" -out "${TARBALL}.enc"
rm -f "$TARBALL"
echo "OK: ${TARBALL}.enc ($(du -h "${TARBALL}.enc" | cut -f1))"
