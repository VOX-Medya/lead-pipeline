#!/bin/bash
# Şifreli arşivi açar: ./decrypt_archive.sh archive/emails_....tar.gz.enc
# Şifreyi macOS Keychain'den alır; çıktı decrypted/ klasörüne açılır.
set -e
cd "$(dirname "$0")"
f="$1"
[ -f "$f" ] || { echo "kullanım: $0 archive/dosya.tar.gz.enc"; exit 1; }
SERVICE="lead-pipeline-archive"
ACCOUNT="owner"
KEY=$(security find-generic-password -s "$SERVICE" -a "$ACCOUNT" -w)
out="${f%.enc}"
openssl enc -d -aes-256-cbc -pbkdf2 -pass pass:"$KEY" -in "$f" -out "$out"
mkdir -p decrypted
tar -xzf "$out" -C decrypted
rm -f "$out"
echo "OK: decrypted/ klasörüne açıldı"
