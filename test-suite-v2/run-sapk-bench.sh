#!/bin/bash
set -e

# === CONFIG ===
ENDPOINT="http://127.0.0.1:20132/api/v1/chat/completions"
MODEL="sapk/claude-opus-4.8"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."
PROMPT_DIR="/root/.openclaw/workspace/test-suite-v2/prompts"
OUT_DIR="/root/.openclaw/workspace/test-suite-v2/responses-live-sapk/sapk__claude-opus-4-8"
COOKIE_SCRIPT="/root/.openclaw/workspace/scripts/_mint_cookie.py"
MAX_RETRIES=2
RETRY_WAIT=8
TASK_WAIT=2

mkdir -p "$OUT_DIR"

# Function to mint auth cookie
mint_cookie() {
    python3 "$COOKIE_SCRIPT" 2>/dev/null
}

# Function to call API and save response
call_task() {
    local TASK="$1"
    local PROMPT_FILE="$PROMPT_DIR/$TASK.txt"
    local OUT_TXT="$OUT_DIR/$TASK.txt"
    local OUT_META="$OUT_DIR/$TASK.meta.json"

    echo "=== $TASK ==="

    # Read prompt
    local PROMPT=$(cat "$PROMPT_FILE" | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")

    # Mint cookie
    local COOKIE=$(mint_cookie)

    # Build JSON payload
    local PAYLOAD=$(cat <<EOF
{
  "model": "$MODEL",
  "messages": [
    {"role": "system", "content": $(echo "$SYSTEM_PROMPT" | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")},
    {"role": "user", "content": $PROMPT}
  ],
  "temperature": 0.2,
  "top_p": 1,
  "max_tokens": 8000,
  "stream": false
}
EOF
)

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

        local HTTP_CODE=$(curl -s -w "%{http_code}" -o "$TMPFILE" \
            -X POST "$ENDPOINT" \
            -H "Content-Type: application/json" \
            -H "Cookie: $COOKIE" \
            -d "$PAYLOAD" \
            --max-time 300)

        local END_TIME=$(date +%s.%N)
        DURATION=$(echo "$END_TIME - $START_TIME" | bc -l)

        if [ "$HTTP_CODE" = "200" ]; then
            # Extract content
            CONTENT=$(python3 -c "
import json, sys
try:
    data = json.load(open('$TMPFILE'))
    choice = data.get('choices', [{}])[0]
    msg = choice.get('message', {})
    content = msg.get('content', '')
    # Also extract usage
    usage = data.get('usage', {})
    with open('${TMPFILE}.usage', 'w') as f:
        json.dump(usage, f)
    print(content, end='')
except Exception as e:
    print('', end='')
    sys.stderr.write(f'Parse error: {e}\n')
" 2>/dev/null)

            if [ -f "${TMPFILE}.usage" ]; then
                USAGE=$(cat "${TMPFILE}.usage")
                rm -f "${TMPFILE}.usage"
            fi

            if [ -n "$CONTENT" ] && [ "$CONTENT" != "null" ]; then
                STATUS="ok"
                echo "  OK: ${#CONTENT} chars, ${DURATION}s"
                echo "$CONTENT" > "$OUT_TXT"
                rm -f "$TMPFILE"
                break
            else
                echo "  Empty content (attempt $ATTEMPT)"
                STATUS="empty_content"
                rm -f "$TMPFILE"
                if [ $ATTEMPT -le $MAX_RETRIES ]; then
                    sleep "$RETRY_WAIT"
                fi
            fi
        else
            echo "  HTTP $HTTP_CODE (attempt $ATTEMPT)"
            cat "$TMPFILE"
            STATUS="http_${HTTP_CODE}"
            rm -f "$TMPFILE"
            if [ $ATTEMPT -le $MAX_RETRIES ]; then
                sleep "$RETRY_WAIT"
            fi
        fi
    done

    # If still no content after all retries, save what we have
    if [ -z "$CONTENT" ] || [ "$CONTENT" = "null" ]; then
        CONTENT=""
        echo "$CONTENT" > "$OUT_TXT"
    fi

    # Save metadata
    local NOW=$(date "+%Y-%m-%d %H:%M:%S %z")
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

# Run all 11 tasks
for T in T01 T02 T03 T04 T05 T06 T07 T08 T09 T10 T11; do
    call_task "$T"
    if [ "$T" != "T11" ]; then
        sleep "$TASK_WAIT"
    fi
done

# Generate SUMMARY.txt
echo "Generating summary..."
python3 <<'PYEOF'
import json, os, glob

out_dir = "/root/.openclaw/workspace/test-suite-v2/responses-live-sapk/sapk__claude-opus-4-8"
model = "sapk/claude-opus-4.8"

lines = [f"SUMMARY for {model}", "=" * 60, ""]
tasks = []
total_chars = 0
total_duration = 0
ok_count = 0

for t in sorted([f"T{i:02d}" for i in range(1, 12)]):
    meta_path = os.path.join(out_dir, f"{t}.meta.json")
    txt_path = os.path.join(out_dir, f"{t}.txt")
    if not os.path.exists(meta_path):
        lines.append(f"{t}: NO META FILE")
        continue
    
    with open(meta_path) as f:
        meta = json.load(f)
    
    status = meta.get("status", "?")
    duration = meta.get("duration_s", 0)
    content_len = meta.get("content_length", 0)
    attempt = meta.get("attempt", 0)
    usage = meta.get("usage", {})
    
    total_duration += duration
    total_chars += content_len
    
    if status == "ok":
        ok_count += 1
    
    tokens = usage.get("total_tokens", "?")
    lines.append(f"{t}: {status} | {duration:.1f}s | {content_len} chars | attempt {attempt} | tokens={tokens}")

lines.append("")
lines.append(f"Total: {ok_count}/11 ok | {total_duration:.1f}s total | {total_chars} total chars")
lines.append("")

with open(os.path.join(out_dir, "SUMMARY.txt"), "w") as f:
    f.write("\n".join(lines))

print("\n".join(lines))
PYEOF

echo "Done! Summary saved."
