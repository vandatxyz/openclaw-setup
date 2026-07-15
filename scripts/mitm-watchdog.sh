#!/usr/bin/env bash
# MITM watchdog: restart 9router-mitm if RSS exceeds threshold.
# Cron-driven safety net for the MITM memory leak (certCache + TLS state).
# Logs every action to /var/log/mitm-watchdog.log.

set -u

CONTAINER="${CONTAINER:-9router-mitm}"
THRESHOLD_KB="${THRESHOLD_KB:-1500000}"   # 1.5 GB
LOG_FILE="${LOG_FILE:-/var/log/mitm-watchdog.log}"

ts() { date '+%Y-%m-%dT%H:%M:%S%z'; }
log() { printf '%s %s\n' "$(ts)" "$*" >> "$LOG_FILE"; }

# Find MITM child PID inside container (not the standalone wrapper).
pid=$(docker exec "$CONTAINER" sh -c 'pgrep -f "src/mitm/server.js" | head -1' 2>/dev/null || true)

if [ -z "${pid:-}" ]; then
  log "skip: cannot find MITM child PID in $CONTAINER"
  exit 0
fi

rss_kb=$(docker exec "$CONTAINER" sh -c "awk '/VmRSS:/ {print \$2}' /proc/$pid/status" 2>/dev/null || true)

if [ -z "${rss_kb:-}" ] || ! [[ "$rss_kb" =~ ^[0-9]+$ ]]; then
  log "skip: cannot read RSS for PID $pid"
  exit 0
fi

if [ "$rss_kb" -gt "$THRESHOLD_KB" ]; then
  log "RSS=${rss_kb}kB > ${THRESHOLD_KB}kB — restarting $CONTAINER"
  if docker restart "$CONTAINER" >/dev/null 2>&1; then
    log "restart OK"
  else
    log "restart FAILED"
    exit 1
  fi
else
  # Quiet success — only log every 4th run to reduce noise.
  minute=$(date +%M)
  if [ "$((10#$minute % 60))" = "0" ]; then
    log "ok: RSS=${rss_kb}kB (threshold ${THRESHOLD_KB}kB)"
  fi
fi
