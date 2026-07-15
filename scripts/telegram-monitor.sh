#!/bin/bash
# Server health monitor — pure shell, no AI, sends directly to Telegram
# Called by crontab every 30 minutes
# Only sends on alerts (🟡) + daily ping at 8:00

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
TOKEN_FILE="/root/secrets/monitor-bot-token.txt"
CHAT_ID="5070723470"
HOUR=$(date +%H)

if [ ! -f "$TOKEN_FILE" ]; then
    echo "Error: token file not found" >&2
    exit 1
fi

BOT_TOKEN=$(cat "$TOKEN_FILE")

# Run monitor script
MONITOR_OUTPUT=$(bash "$SCRIPT_DIR/server-monitor.sh" 2>&1)
MONITOR_EXIT=$?

# Decide whether to send
SEND=false

if [ $MONITOR_EXIT -ne 0 ]; then
    MONITOR_OUTPUT="⚠️ Monitor script failed (exit $MONITOR_EXIT)
$MONITOR_OUTPUT"
    SEND=true
elif echo "$MONITOR_OUTPUT" | grep -q '🟡'; then
    SEND=true
elif [ "$HOUR" = "08" ]; then
    SEND=true
fi

[ "$SEND" = false ] && exit 0

# Write message to temp file and use --data-binary to avoid escaping issues
TMPFILE=$(mktemp /tmp/telegram-monitor-XXXXXX)
trap 'rm -f "$TMPFILE"' EXIT

cat > "$TMPFILE" <<EOF
chat_id=$CHAT_ID
text=$MONITOR_OUTPUT
EOF

curl -s -X POST \
    "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
    --data-urlencode "chat_id=${CHAT_ID}" \
    --data-urlencode "text=${MONITOR_OUTPUT}" \
    -o /dev/null \
    -w "" 2>/dev/null
