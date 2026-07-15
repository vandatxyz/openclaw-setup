#!/bin/bash
# Server monitor — outputs to stdout, called by OpenClaw cron isolated agent

NOW=$(date +"%H:%M")
HOST_FREE=$(free -m | awk 'NR==2{print $7}')
LOAD=$(awk '{print $1}' /proc/loadavg)
DISK=$(df / | awk 'NR==2{print $5}')
RAM_USED=$(free -m | awk 'NR==2{print $3}')
RAM_TOTAL=$(free -m | awk 'NR==2{print $2}')
SWAP=$(free -m | awk 'NR==3{print $3}')

# Container status (status only, format: "running" or other)
BLUE_S=$(docker inspect --format '{{.State.Status}}' 9router-blue 2>/dev/null)
GREEN_S=$(docker inspect --format '{{.State.Status}}' 9router-green 2>/dev/null)
MITM_S=$(docker inspect --format '{{.State.Status}}' 9router-mitm 2>/dev/null)

# RSS
BLUE_RSS=$(docker stats --no-stream 9router-blue --format '{{.MemUsage}}' 2>/dev/null | awk '{print $1}')
GREEN_RSS=$(docker stats --no-stream 9router-green --format '{{.MemUsage}}' 2>/dev/null | awk '{print $1}')
MITM_RSS=$(docker stats --no-stream 9router-mitm --format '{{.MemUsage}}' 2>/dev/null | awk '{print $1}')

# Restart counts
BLUE_R=$(docker inspect --format '{{.RestartCount}}' 9router-blue 2>/dev/null)
GREEN_R=$(docker inspect --format '{{.RestartCount}}' 9router-green 2>/dev/null)
MITM_R=$(docker inspect --format '{{.RestartCount}}' 9router-mitm 2>/dev/null)

# Alert
ALERT=""
[ "$HOST_FREE" -lt 500 ] && ALERT="$ALERT | RAM<500MB"
[ "$SWAP" -gt 100 ] && ALERT="$ALERT | swap=${SWAP}MB"
[ "$BLUE_S" != "running" ] && ALERT="$ALERT | blue=$BLUE_S"
[ "$GREEN_S" != "running" ] && ALERT="$ALERT | green=$GREEN_S"
[ "$MITM_S" != "running" ] && ALERT="$ALERT | mitm=$MITM_S"

ICON="🟢"
[ -n "$ALERT" ] && ICON="🟡"

cat <<EOF
⏰ $NOW $ICON
📊 Load $LOAD · disk $DISK · RAM $RAM_USED/$RAM_TOTAL · swap ${SWAP}MB
🐳 blue $BLUE_RSS (r$BLUE_R) · green $GREEN_RSS (r$GREEN_R) · mitm $MITM_RSS (r$MITM_R)
$([ -n "$ALERT" ] && echo "⚠️$ALERT")
EOF
