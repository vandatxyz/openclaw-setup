#!/bin/bash
# EMERGENCY ROLLBACK to pre-HA state.
# Run if cutover fails or 9router proxy stops responding.

set -x

# 1. Disable nginx 9router site (frees port 20128)
rm -f /etc/nginx/sites-enabled/9router.conf
rm -f /etc/nginx/conf.d/9router-upstream.conf
nginx -t && nginx -s reload

# 2. Stop watcher
systemctl stop 9router-ha-watcher.service 2>/dev/null
systemctl disable 9router-ha-watcher.service 2>/dev/null

# 3. Stop blue/green
cd /root/bluegreen && docker compose -f docker-compose.bluegreen.yml down

# 4. Restart original 9router (already in compose)
cd /root/9router_custom && docker compose -f docker-compose.mitm.yml up -d 9router

# 5. Restart mitm to re-resolve DNS
docker restart 9router-mitm

# 6. Verify
sleep 3
curl -sf --max-time 5 http://127.0.0.1:20128/api/health && echo "ROLLBACK OK"
