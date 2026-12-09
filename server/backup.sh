#!/bin/bash
# Daily world backup (cron, 04:00). Flushes the world to disk over RCON and
# pauses autosave while tar runs so the archive is consistent.
set -euo pipefail

SERVER_DIR="/home/maxmason/minecraft-server"
BACKUP_DIR="/home/maxmason/minecraft-backups"
MC="/home/maxmason/bin/mc"
DATE=$(date +%Y-%m-%d_%H-%M-%S)
BACKUP_NAME="backup_${1:-}${1:+_}$DATE.tar.gz"

mkdir -p "$BACKUP_DIR"

server_up=0
if "$MC" save-off >/dev/null 2>&1; then
  server_up=1
  trap '"$MC" save-on >/dev/null 2>&1 || true' EXIT
  "$MC" save-all flush >/dev/null
fi

tar -czf "$BACKUP_DIR/$BACKUP_NAME" -C "$SERVER_DIR" world

# Keep 7 days of dailies; labelled backups (e.g. pre-update) are pruned after 14.
find "$BACKUP_DIR" -name "backup_2*.tar.gz" -mtime +7 -delete
find "$BACKUP_DIR" -name "backup_*_2*.tar.gz" -mtime +14 -delete

echo "Backup complete: $BACKUP_NAME (server was $([ $server_up = 1 ] && echo up || echo down))"
