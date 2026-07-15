#!/bin/bash
set -e

# === CONFIG ===
ENDPOINT="http://127.0.0.1:20131/api/v1/chat/completions"   # blue (znf creds live here)
MODEL="znf/claude-opus-4-8"
COOKIE_SCRIPT="/root/.openclaw/workspace/scripts/_mint_cookie.py"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."
PROMPT_DIR="/root/.openclaw/workspace/test-suite-v2/prompts"
OUT_DIR="/root/.openclaw/workspace/test-suite-v2/responses-live-znf/znf__claude-opus-4-8"
MAX_RETRIES=4
RETRY_WAIT=20
TASK_WAIT=12

mkdir -p "$OUT_DIR"

call_task() {
    local TASK="$1"
    local PROMPT_FILE="$PROMPT_DIR/$TASK.txt"
    local OUT_TXT="$OUT_DIR/$TASK.txt"
    local OUT_META="$OUT_DIR/$TASK.meta.json"

    echo "=== $TASK ==="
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
  "max_tokens": 280000,
  "stream": true
}
EOF
)" \
            --max-time 360)

        local END_TIME=$(date +%s.%N)
        DURATION=$(echo "$END_TIME - $START_TIME" | bc -l)

        if [ "$HTTP_CODE" = "200" ]; then
            local STREAM_OUTPUT=$(python3 -c "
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
# strip leading literal <think></think> wrapper emitted by translator
full_content = re.sub(r'^\s*<think>.*?</think>', '', full_content, flags=re.DOTALL).strip()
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

                if [ -n "$PARSED_USAGE" ]; then
                    USAGE="$PARSED_USAGE"
                fi

                if [ -n "$PARSED_CONTENT" ]; then
                    CONTENT="$PARSED_CONTENT"
                    STATUS="ok"
                    echo "  OK: ${#CONTENT} chars, ${DURATION}s"
                    echo "$CONTENT" > "$OUT_TXT"
                    rm -f "$TMPFILE"
                    break
                else
                    echo "  Empty content after stream parse (attempt $ATTEMPT)"
                    STATUS="empty_content"
                    rm -f "$TMPFILE"
                    if [ $ATTEMPT -le $MAX_RETRIES ]; then
                        sleep "$RETRY_WAIT"
                    fi
                fi
            else
                echo "  Failed to parse stream output (attempt $ATTEMPT)"
                STATUS="parse_error"
                rm -f "$TMPFILE"
                if [ $ATTEMPT -le $MAX_RETRIES ]; then
                    sleep "$RETRY_WAIT"
                fi
            fi
        else
            echo "  HTTP $HTTP_CODE (attempt $ATTEMPT)"
            head -c 300 "$TMPFILE"; echo
            STATUS="http_${HTTP_CODE}"
            rm -f "$TMPFILE"
            if [ $ATTEMPT -le $MAX_RETRIES ]; then
                # backoff harder on 429
                if [ "$HTTP_CODE" = "429" ]; then
                    sleep $((RETRY_WAIT * 2))
                else
                    sleep "$RETRY_WAIT"
                fi
            fi
        fi
    done

    if [ -z "$CONTENT" ] || [ "$CONTENT" = "null" ]; then
        CONTENT=""
        echo "$CONTENT" > "$OUT_TXT"
    fi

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
  "content_length": $CONTENT_LEN,
  "timestamp": "$NOW"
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

echo "Generating summary..."
python3 <<'PYEOF'
import json, os

out_dir = "/root/.openclaw/workspace/test-suite-v2/responses-live-znf/znf__claude-opus-4-8"
model = "znf/claude-opus-4-8"

lines = [f"SUMMARY for {model}", "=" * 60, ""]
total_chars = 0
total_duration = 0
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

with open(os.path.join(out_dir, "SUMMARY.txt"), "w") as f:
    f.write("\n".join(lines))
print("\n".join(lines))
PYEOF

echo "Done! Summary saved."
