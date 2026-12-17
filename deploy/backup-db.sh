#!/usr/bin/env bash
# Бэкап SQLite (онлайн, через .backup) в ~/backups/labs/, хранится 14 последних копий.
set -euo pipefail
DB=${DB:-$HOME/labs-platform/deploy/data/labs.db}
OUT=${OUT:-$HOME/backups/labs}
KEEP=${KEEP:-14}
mkdir -p "$OUT"
dst="$OUT/labs-$(date +%Y%m%d-%H%M%S).db"
sqlite3 "$DB" ".backup '$dst'"
sqlite3 "$dst" "PRAGMA integrity_check;" | grep -qx ok
ls -1t "$OUT"/labs-*.db | tail -n +$((KEEP + 1)) | xargs -r rm --
echo "бэкап: $dst"
