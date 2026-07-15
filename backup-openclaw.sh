#!/bin/bash
# OpenClaw daily backup script
# - Snapshots ~/.openclaw (config + workspace + skills + memory + identity + agents state)
# - Excludes large/volatile dirs (logs, media, queues, tasks)
# - Keeps last 7 backups, deletes older
# - Logs to /root/backups/backup.log

set -euo pipefail

BACKUP_DIR="/root/backups"
SOURCE_PARENT="/root"
SOURCE_NAME=".openclaw"
KEEP=7
LOG="$BACKUP_DIR/backup.log"

mkdir -p "$BACKUP_DIR"

TS="$(date +%F-%H%M%S)"
OUT="$BACKUP_DIR/openclaw-$TS.tar.gz"

{
  echo "===== $(date -Iseconds) START ====="
  echo "Output: $OUT"
  df -h "$BACKUP_DIR" | tail -n 1
} >> "$LOG"

# Create archive
tar --exclude="$SOURCE_NAME/logs" \
    --exclude="$SOURCE_NAME/media" \
    --exclude="$SOURCE_NAME/delivery-queue" \
    --exclude="$SOURCE_NAME/session-delivery-queue" \
    --exclude="$SOURCE_NAME/tasks" \
    --exclude="$SOURCE_NAME/workspace/.git" \
    --exclude="$SOURCE_NAME/workspace/openclaw-fresh" \
    --exclude="$SOURCE_NAME/workspace/tmp" \
    --warning=no-file-changed \
    -czf "$OUT" -C "$SOURCE_PARENT" "$SOURCE_NAME" 2>>"$LOG" || {
  echo "$(date -Iseconds) ERROR: tar failed (rc=$?)" >> "$LOG"
  exit 1
}

SIZE="$(du -h "$OUT" | awk '{print $1}')"
ENTRIES="$(tar -tzf "$OUT" | wc -l)"

# Rotation: keep last $KEEP files
mapfile -t OLD < <(ls -1t "$BACKUP_DIR"/openclaw-*.tar.gz 2>/dev/null | tail -n +$((KEEP+1)))
REMOVED=0
for f in "${OLD[@]:-}"; do
  [ -n "$f" ] || continue
  rm -f "$f" && REMOVED=$((REMOVED+1))
  echo "$(date -Iseconds) ROTATED: removed $f" >> "$LOG"
done

REMAIN="$(ls -1 "$BACKUP_DIR"/openclaw-*.tar.gz 2>/dev/null | wc -l)"

{
  echo "OK size=$SIZE entries=$ENTRIES removed=$REMOVED kept=$REMAIN"
  echo "===== $(date -Iseconds) END ====="
  echo
} >> "$LOG"

exit 0
