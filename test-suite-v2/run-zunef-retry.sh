#!/bin/bash
set -e

ENDPOINT="http://127.0.0.1:20132/api/v1/chat/completions"
MODEL="zunef/claude-opus-4-8"
COOKIE_SCRIPT="/root/.openclaw/workspace/scripts/_mint_cookie.py"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."
PROMPT_DIR="/root/.openclaw/workspace/test-suite-v2/prompts"
OUT_DIR="/root/.openclaw/workspace/test-suite-v2/responses-live-zunef/zunef__claude-opus-4-8"
MAX_RETRIES=3
RETRY_WAIT=15
TASK_WAIT=10

mkdir -p "$OUT_DIR"

call_task() {
    local TASK="$1"
    local PROMPT_FILE="$PROMPT_DIR/$TASK.txt"
    local OUT_TXT="$OUT_DIR/$TASK.txt"
    local OUT_META="$OUT_DIR/$TASK.meta.json"

    echo "=== $TASK (retry) ==="
    local PROMPT=$(cat "$PROMPT_FILE" | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")
    local SYSTEM=$(echo "$SYSTEM_PROMPT" | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")

    local ATTEMPT=0
    local CONTENT=""
    local DURATION=0
    local USAGE="{}"
    local STATUS="fail"

    while [ $ATTEMPT -le $MAX_RETRIES ]; do
        ATTEMPT=$((ATTEMPT + 1))
        echo "  Attempt $ATTEMPT..."

        local TMPFILE=$(mktemp)
        local START_TIME=$(date +%s.%N)

        local COOKIE=$(python3 "$COOKIE_SCRIPT" 2>/dev/null)

        local HTTP_CODE=$(curl -s -w "%{http_code}" -o "$TMPFILE" \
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
  "max_tokens": 8000,
  "stream": true
}
EOF
)" \
            --max-time 300)

        local END_TIME=$(date +%s.%N)
        DURATION=$(echo "$END_TIME - $START_TIME" | bc -l)
        # ensure leading zero so JSON stays valid (e.g. .07 -> 0.07)
        DURATION=$(printf "%.6f" "$DURATION")

        if [ "$HTTP_CODE" = "200" ]; then
            local STREAM_OUTPUT=$(python3 -c "
import json, sys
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
        except:
            pass
full_content = ''.join(content_parts)
result = {
    'content': full_content,
    'finish_reason': last_finish,
    'usage': usage_data
}
print(json.dumps(result, ensure_ascii=False))
" 2>/dev/null)
            
            if [ -n "$STREAM_OUTPUT" ]; then
                local PARSED_CONTENT=$(echo "$STREAM_OUTPUT" | python3 -c "import json,sys; print(json.load(sys.stdin)['content'])" 2>/dev/null)
                local PARSED_USAGE=$(echo "$STREAM_OUTPUT" | python3 -c "import json,sys; print(json.dumps(json.load(sys.stdin)['usage']))" 2>/dev/null)
                
                [ -n "$PARSED_USAGE" ] && USAGE="$PARSED_USAGE"

                if [ -n "$PARSED_CONTENT" ]; then
                    CONTENT="$PARSED_CONTENT"
                    STATUS="ok"
                    echo "  OK: ${#CONTENT} chars, ${DURATION}s"
                    echo "$CONTENT" > "$OUT_TXT"
                    rm -f "$TMPFILE"
                    break
                else
                    echo "  Empty content (attempt $ATTEMPT)"
                    STATUS="empty_content"
                    rm -f "$TMPFILE"
                    [ $ATTEMPT -le $MAX_RETRIES ] && sleep "$RETRY_WAIT"
                fi
            else
                echo "  Parse error (attempt $ATTEMPT)"
                STATUS="parse_error"
                rm -f "$TMPFILE"
                [ $ATTEMPT -le $MAX_RETRIES ] && sleep "$RETRY_WAIT"
            fi
        else
            echo "  HTTP $HTTP_CODE (attempt $ATTEMPT)"
            STATUS="http_${HTTP_CODE}"
            rm -f "$TMPFILE"
            if [ $HTTP_CODE = "429" ]; then
                echo "  Rate limited — waiting 30s..."
                sleep 30
            elif [ $ATTEMPT -le $MAX_RETRIES ]; then
                sleep "$RETRY_WAIT"
            fi
        fi
    done

    [ -z "$CONTENT" -o "$CONTENT" = "null" ] && CONTENT="" && echo "$CONTENT" > "$OUT_TXT"

    local CONTENT_LEN=${#CONTENT}
    cat > "$OUT_META" <<METAEOF
{
  "task": "$TASK",
  "model": "$MODEL",
  "status": "$STATUS",
  "duration_s": $DURATION,
  "usage": $USAGE,
  "attempt": $ATTEMPT,
  "content_length": $CONTENT_LEN
}
METAEOF
    echo
}

for T in T02 T09 T10 T11; do
    call_task "$T"
    sleep "$TASK_WAIT"
done

echo "Retry done."
