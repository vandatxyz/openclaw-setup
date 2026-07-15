#!/bin/bash
# Run ONE task against znf/claude-opus-4-8 with self-verify system prompt.
# Usage: bash run-one-selfverify.sh T01
set -e
TASK="$1"

ENDPOINT="http://127.0.0.1:20131/api/v1/chat/completions"
MODEL="znf/claude-opus-4-8"
COOKIE_SCRIPT="/root/.openclaw/workspace/scripts/_mint_cookie.py"
SYSTEM_PROMPT="$(cat /root/.openclaw/workspace/test-suite-v2/prompts/_system_selfverify_concise.txt)"
PROMPT_DIR="/root/.openclaw/workspace/test-suite-v2/prompts"
OUT_DIR="/root/.openclaw/workspace/test-suite-v2/responses-live-znf-selfverify/znf__claude-opus-4-8"
MAX_RETRIES=5
RETRY_WAIT=20

mkdir -p "$OUT_DIR"

PROMPT_FILE="$PROMPT_DIR/$TASK.txt"
OUT_TXT="$OUT_DIR/$TASK.txt"
OUT_META="$OUT_DIR/$TASK.meta.json"

PROMPT=$(cat "$PROMPT_FILE" | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")
SYSTEM=$(printf '%s' "$SYSTEM_PROMPT" | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")

ATTEMPT=0
CONTENT=""
DURATION=0
USAGE="{}"
STATUS="fail"

while [ $ATTEMPT -le $MAX_RETRIES ]; do
    ATTEMPT=$((ATTEMPT + 1))
    echo "[$TASK] attempt $ATTEMPT"
    TMPFILE=$(mktemp)
    START_TIME=$(date +%s.%N)
    COOKIE=$(python3 "$COOKIE_SCRIPT" 2>/dev/null)

    HTTP_CODE=$(curl -s -w "%{http_code}" -o "$TMPFILE" \
        -X POST "$ENDPOINT" \
        -H "Content-Type: application/json" \
        -H "Cookie: $COOKIE" \
        -d "$(cat <<EOF
{
  "model": "$MODEL",
  "messages": [
    {"role": "system", "content": $SYSTEM},
    {"role": "user", "content": $PROMPT}
  ],
  "temperature": 0.2,
  "top_p": 1,
  "max_tokens": 280000,
  "stream": true
}
EOF
)" \
        --max-time 480)

    END_TIME=$(date +%s.%N)
    DURATION=$(echo "$END_TIME - $START_TIME" | bc -l)

    if [ "$HTTP_CODE" = "200" ]; then
        STREAM_OUTPUT=$(python3 -c "
import json, sys, re
content_parts = []
usage_data = {}
last_finish = None
with open('$TMPFILE') as f:
    for line in f:
        line = line.strip()
        if not line.startswith('data: '):
            continue
        d = line[6:]
        if d == '[DONE]':
            break
        try:
            chunk = json.loads(d)
            for c in chunk.get('choices', []):
                delta = c.get('delta', {})
                if delta.get('content'):
                    content_parts.append(delta['content'])
                if c.get('finish_reason'):
                    last_finish = c['finish_reason']
                if c.get('usage'):
                    usage_data = c['usage']
            if chunk.get('usage'):
                usage_data = chunk['usage']
        except:
            pass
full_content = ''.join(content_parts)
full_content = re.sub(r'^\s*<think>.*?</think>', '', full_content, flags=re.DOTALL).strip()
print(json.dumps({'content': full_content, 'finish_reason': last_finish, 'usage': usage_data}, ensure_ascii=False))
" 2>/dev/null)

        if [ -n "$STREAM_OUTPUT" ]; then
            PARSED_CONTENT=$(echo "$STREAM_OUTPUT" | python3 -c "import json,sys; print(json.load(sys.stdin)['content'])" 2>/dev/null)
            PARSED_USAGE=$(echo "$STREAM_OUTPUT" | python3 -c "import json,sys; print(json.dumps(json.load(sys.stdin)['usage']))" 2>/dev/null)
            [ -n "$PARSED_USAGE" ] && USAGE="$PARSED_USAGE"
            if [ -n "$PARSED_CONTENT" ]; then
                CONTENT="$PARSED_CONTENT"
                STATUS="ok"
                echo "[$TASK] OK: ${#CONTENT} chars, ${DURATION}s"
                echo "$CONTENT" > "$OUT_TXT"
                rm -f "$TMPFILE"
                break
            else
                STATUS="empty_content"; echo "[$TASK] empty (attempt $ATTEMPT)"
            fi
        else
            STATUS="parse_error"; echo "[$TASK] parse_error"
        fi
    else
        STATUS="http_${HTTP_CODE}"; echo "[$TASK] HTTP $HTTP_CODE"; head -c 200 "$TMPFILE"; echo
    fi
    rm -f "$TMPFILE"
    if [ $ATTEMPT -le $MAX_RETRIES ]; then
        if [ "$HTTP_CODE" = "429" ]; then sleep $((RETRY_WAIT * 2)); else sleep "$RETRY_WAIT"; fi
    fi
done

if [ -z "$CONTENT" ] || [ "$CONTENT" = "null" ]; then CONTENT=""; echo "$CONTENT" > "$OUT_TXT"; fi

NOW=$(date "+%Y-%m-%d %H:%M:%S %z")
CONTENT_LEN=${#CONTENT}
cat > "$OUT_META" <<METAEOF
{
  "task": "$TASK",
  "model": "$MODEL",
  "status": "$STATUS",
  "duration_s": $DURATION,
  "usage": $USAGE,
  "attempt": $ATTEMPT,
  "content_length": $CONTENT_LEN,
  "timestamp": "$NOW"
}
METAEOF
echo "[$TASK] done -> status=$STATUS"
