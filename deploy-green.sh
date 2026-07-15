#!/bin/bash
# Recreate green with new image, verify Zunef fix, auto-rollback if unhealthy.
set -u
LOG=/root/db-recover/deploy-green.log
COMPOSE=/root/bluegreen/docker-compose.bluegreen.yml
echo "===== DEPLOY GREEN $(date '+%F %T') =====" > "$LOG"
log(){ echo "[$(date '+%H:%M:%S')] $*" | tee -a "$LOG"; }

OLD_ID=$(docker inspect 9router-green --format '{{.Image}}' 2>/dev/null)
log "old green image id: $OLD_ID"

log "recreating green with new image"
docker compose -f "$COMPOSE" up -d --no-deps --force-recreate 9router-green >>"$LOG" 2>&1

log "waiting 20s for boot"
sleep 20

RUN=$(docker ps --filter name=9router-green --format '{{.Names}}')
HC=""
for i in 1 2 3 4 5; do
  HC=$(docker exec 9router-green sh -c 'wget -qO- http://127.0.0.1:20128/api/health 2>&1 | head -c 60' 2>/dev/null)
  log "probe $i: running=$RUN health=$HC"
  [ -n "$RUN" ] && echo "$HC" | grep -q '"ok":true' && break
  sleep 3
done

if [ -n "$RUN" ] && echo "$HC" | grep -q '"ok":true'; then
  log "SUCCESS: green up and healthy with new image"
  log "DONE-OK"
else
  log "FAILURE -> rollback to $OLD_ID"
  docker tag "$OLD_ID" vandatxyz/9router:green-rollback 2>>"$LOG"
  # best effort: recreate from previous image id
  docker stop 9router-green >>"$LOG" 2>&1
  docker rm 9router-green >>"$LOG" 2>&1
  docker run -d --name 9router-green --restart unless-stopped "$OLD_ID" >>"$LOG" 2>&1
  sleep 10
  docker ps --filter name=9router-green --format '{{.Names}} {{.Status}}' | tee -a "$LOG"
  log "ROLLBACK-DONE"
fi
