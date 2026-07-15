#!/bin/bash
set -e

# === CONFIG ===
ENDPOINT="http://127.0.0.1:20132/api/v1/chat/completions"
MODEL="ttf/gpt-5.6-sol-thinking"
COOKIE_SCRIPT="/root/.openclaw/workspace/scripts/_mint_cookie.py"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."
PROMPT_DIR="/root/.openclaw/workspace/test-suite-v2/prompts"
OUT_DIR="/root/.openclaw/workspace/test-suite-v2/responses-live-ttf/ttf__gpt-5.6-sol-thinking"
MAX_RETRIES=2
RETRY_WAIT=8
TASK_WAIT=5

mkdir -p "$OUT_DIR"

call_task() {
    local TASK="$1"
    local PROMPT_FILE="$PROMPT_DIR/$TASK.txt"
    local OUT_TXT="$OUT_DIR/$TASK.txt"
    local OUT_META="$OUT_DIR/$TASK.meta.json"

    # Skip if already ok
    if [ -f "$OUT_META" ] && [ -s "$OUT_TXT" ]; then
        local PREV_STATUS
        PREV_STATUS=$(python3 -c "import json; print(json.load(open('$OUT_META')).get('status',''))" 2>/dev/null || true)
        if [ "$PREV_STATUS" = "ok" ]; then
            echo "=== $TASK === already ok, skip"
            return 0
        fi
    fi

    echo "=== $TASK ==="
    local PROMPT
    PROMPT=$(cat "$PROMPT_FILE" | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")
    local SYSTEM
    SYSTEM=$(echo "$SYSTEM_PROMPT" | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")

    local ATTEMPT=0
    local CONTENT=""
    local DURATION=0
    local USAGE="{}"
    local STATUS="fail"

    while [ $ATTEMPT -le $MAX_RETRIES ]; do
        ATTEMPT=$((ATTEMPT + 1))
        echo "  Attempt $ATTEMPT..."

        local TMPFILE
        TMPFILE=$(mktemp)
        local START_TIME
        START_TIME=$(date +%s.%N)

        local COOKIE
        COOKIE=$(python3 "$COOKIE_SCRIPT" 2>/dev/null)

        local HTTP_CODE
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
  "max_tokens": 200000,
  "stream": true
}
EOF
)" \
            --max-time 300)

        local END_TIME
        END_TIME=$(date +%s.%N)
        DURATION=$(echo "$END_TIME - $START_TIME" | bc -l)

        if [ "$HTTP_CODE" = "200" ]; then
            local STREAM_OUTPUT
            STREAM_OUTPUT=$(python3 -c "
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
            if chunk.get('usage'):
                usage_data = chunk['usage']
            for c in chunk.get('choices', []):
                delta = c.get('delta', {})
                if delta.get('content'):
                    content_parts.append(delta['content'])
                if c.get('finish_reason'):
                    last_finish = c['finish_reason']
                if c.get('usage'):
                    usage_data = c['usage']
        except Exception:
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
                local PARSED_CONTENT
                PARSED_CONTENT=$(echo "$STREAM_OUTPUT" | python3 -c "import json,sys; print(json.load(sys.stdin)['content'])" 2>/dev/null)
                local PARSED_USAGE
                PARSED_USAGE=$(echo "$STREAM_OUTPUT" | python3 -c "import json,sys; print(json.dumps(json.load(sys.stdin)['usage']))" 2>/dev/null)

                if [ -n "$PARSED_USAGE" ]; then
                    USAGE="$PARSED_USAGE"
                fi

                if [ -n "$PARSED_CONTENT" ]; then
                    CONTENT="$PARSED_CONTENT"
                    STATUS="ok"
                    echo "  OK: ${#CONTENT} chars, ${DURATION}s"
                    printf '%s' "$CONTENT" > "$OUT_TXT"
                    rm -f "$TMPFILE"
                    break
                else
                    echo "  Empty content after stream parse (attempt $ATTEMPT)"
                    STATUS="empty_content"
                    # Keep raw for debug
                    cp "$TMPFILE" "$OUT_DIR/${TASK}.raw.attempt${ATTEMPT}.txt" 2>/dev/null || true
                    rm -f "$TMPFILE"
                    if [ $ATTEMPT -le $MAX_RETRIES ]; then
                        sleep "$RETRY_WAIT"
                    fi
                fi
            else
                echo "  Failed to parse stream output (attempt $ATTEMPT)"
                STATUS="parse_error"
                cp "$TMPFILE" "$OUT_DIR/${TASK}.raw.attempt${ATTEMPT}.txt" 2>/dev/null || true
                rm -f "$TMPFILE"
                if [ $ATTEMPT -le $MAX_RETRIES ]; then
                    sleep "$RETRY_WAIT"
                fi
            fi
        else
            echo "  HTTP $HTTP_CODE (attempt $ATTEMPT)"
            head -c 500 "$TMPFILE" || true
            echo
            STATUS="http_${HTTP_CODE}"
            cp "$TMPFILE" "$OUT_DIR/${TASK}.raw.attempt${ATTEMPT}.txt" 2>/dev/null || true
            rm -f "$TMPFILE"
            if [ $ATTEMPT -le $MAX_RETRIES ]; then
                sleep "$RETRY_WAIT"
            fi
        fi
    done

    if [ -z "$CONTENT" ] || [ "$CONTENT" = "null" ]; then
        CONTENT=""
        : > "$OUT_TXT"
    fi

    local CONTENT_LEN=${#CONTENT}
    cat > "$OUT_META" <<METAEOF
{
  "task": "$TASK",
  "model": "$MODEL",
  "status": "$STATUS",
  "duration_s": $DURATION,
  "usage": $USAGE,
  "attempt": $ATTEMPT,
  "content_length": $CONTENT_LEN,
  "finished_at": "$(date -Iseconds)"
}
METAEOF
    echo
}

for T in T01 T02 T03 T04 T05 T06 T07 T08 T09 T10 T11; do
    call_task "$T"
    if [ "$T" != "T11" ]; then
        sleep "$TASK_WAIT"
    fi
done

# Generate SUMMARY.txt
echo "Generating summary..."
python3 <<'PYEOF'
import json, os

out_dir = "/root/.openclaw/workspace/test-suite-v2/responses-live-ttf/ttf__gpt-5.6-sol-thinking"
model = "ttf/gpt-5.6-sol-thinking"

lines = [f"SUMMARY for {model}", "=" * 60, ""]
total_chars = 0
total_duration = 0.0
ok_count = 0

for i in range(1, 12):
    t = f"T{i:02d}"
    meta_path = os.path.join(out_dir, f"{t}.meta.json")
    if not os.path.exists(meta_path):
        lines.append(f"{t}: NO META FILE")
        continue

    with open(meta_path) as f:
        meta = json.load(f)

    status = meta.get("status", "?")
    duration = float(meta.get("duration_s", 0) or 0)
    content_len = int(meta.get("content_length", 0) or 0)
    attempt = meta.get("attempt", 0)
    usage = meta.get("usage", {}) or {}

    total_duration += duration
    total_chars += content_len

    if status == "ok":
        ok_count += 1

    tokens = usage.get("total_tokens", usage.get("completion_tokens", "?"))
    lines.append(f"{t}: {status} | {duration:.1f}s | {content_len} chars | attempt {attempt} | tokens={tokens}")

lines.append("")
lines.append(f"Total: {ok_count}/11 ok | {total_duration:.1f}s total | {total_chars} total chars")

with open(os.path.join(out_dir, "SUMMARY.txt"), "w") as f:
    f.write("\n".join(lines))

print("\n".join(lines))
PYEOF

echo "Done! Summary saved."
