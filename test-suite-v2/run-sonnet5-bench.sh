#!/bin/bash
set -e
ENDPOINT="http://127.0.0.1:20131/api/v1/chat/completions"
MODEL="kr/claude-sonnet-5"
COOKIE_SCRIPT="/root/.openclaw/workspace/scripts/_mint_cookie.py"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."
PROMPT_DIR="/root/.openclaw/workspace/test-suite-v2/prompts"
OUT_DIR="/root/.openclaw/workspace/test-suite-v2/responses-live-kr-sonnet5/kr__claude-sonnet-5"
mkdir -p "$OUT_DIR"

parse_wait() {
    local body="$1"
    # Try "reset after Xm Ys" or "reset after Xs"
    local mins=$(echo "$body" | grep -oP 'reset after \K[0-9]+(?=m)' || echo 0)
    local secs=$(echo "$body" | grep -oP 'reset after [0-9]*m ?([0-9]+)s' | grep -oP '[0-9]+(?=s)' || echo 5)
    if [ -z "$secs" ]; then secs=5; fi
    if [ -z "$mins" ]; then mins=0; fi
    echo $((mins * 60 + secs))
}

call_task() {
    local TASK="$1"
    local PROMPT_FILE="$PROMPT_DIR/$TASK.txt"
    local OUT_TXT="$OUT_DIR/$TASK.txt"
    local OUT_META="$OUT_DIR/$TASK.meta.json"
    
    if [ -f "$OUT_TXT" ] && [ -s "$OUT_TXT" ] && [ -f "$OUT_META" ]; then
        local ST=$(python3 -c "import json; print(json.load(open('$OUT_META')).get('status','?'))" 2>/dev/null)
        if [ "$ST" = "ok" ]; then
            echo "  $TASK already done (ok), skip"
            return 0
        fi
    fi
    
    echo "=== $TASK ==="
    local PROMPT=$(cat "$PROMPT_FILE" | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")
    local SYSTEM=$(echo "$SYSTEM_PROMPT" | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")
    
    local ATTEMPT=0
    local MAX_RETRIES=999
    local CONTENT=""
    local DURATION=0
    local USAGE="{}"
    local STATUS="fail"
    local TOTAL_WAIT=0
    
    while [ $ATTEMPT -lt $MAX_RETRIES ]; do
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
{"model":"$MODEL","messages":[{"role":"system","content":$SYSTEM},{"role":"user","content":$PROMPT}],"temperature":0.2,"top_p":1,"max_tokens":280000,"stream":true}
EOF
)" \
            --max-time 300)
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
full_content = re.sub(r'^\s*<think>.*?</think>', '', full_content, flags=re.DOTALL).strip()
result = {'content': full_content, 'finish_reason': last_finish, 'usage': usage_data}
print(json.dumps(result, ensure_ascii=False))
" 2>/dev/null)
            
            if [ -n "$STREAM_OUTPUT" ]; then
                local PARSED_CONTENT=$(echo "$STREAM_OUTPUT" | python3 -c "import json,sys; print(json.load(sys.stdin)['content'])" 2>/dev/null)
                local PARSED_USAGE=$(echo "$STREAM_OUTPUT" | python3 -c "import json,sys; print(json.dumps(json.load(sys.stdin)['usage']))" 2>/dev/null)
                if [ -n "$PARSED_USAGE" ]; then USAGE="$PARSED_USAGE"; fi
                if [ -n "$PARSED_CONTENT" ]; then
                    CONTENT="$PARSED_CONTENT"
                    STATUS="ok"
                    echo "  OK: ${#CONTENT} chars, ${DURATION}s"
                    echo "$CONTENT" > "$OUT_TXT"
                    rm -f "$TMPFILE"
                    break
                fi
            fi
            echo "  Parse error (attempt $ATTEMPT)"
            rm -f "$TMPFILE"
        else
            local ERR_BODY=$(cat "$TMPFILE")
            echo "  HTTP $HTTP_CODE"
            rm -f "$TMPFILE"
        fi
        
        local WAIT=$(parse_wait "$ERR_BODY")
        TOTAL_WAIT=$((TOTAL_WAIT + WAIT))
        echo "  Waiting ${WAIT}s before retry... (total wait: ${TOTAL_WAIT}s)"
        sleep "$WAIT"
    done
    
    if [ -z "$CONTENT" ] || [ "$CONTENT" = "null" ]; then
        CONTENT=""
        echo "$CONTENT" > "$OUT_TXT"
        STATUS="fail"
    fi
    
    local NOW=$(date "+%Y-%m-%d %H:%M:%S %z")
    local CONTENT_LEN=${#CONTENT}
    cat > "$OUT_META" <<METAEOF
{ "task": "$TASK", "model": "$MODEL", "status": "$STATUS", "duration_s": $DURATION, "usage": $USAGE, "attempt": $ATTEMPT, "content_length": $CONTENT_LEN, "total_wait_s": $TOTAL_WAIT, "timestamp": "$NOW" }
METAEOF
    echo "  -> $TASK done: $STATUS (attempts=$ATTEMPT, wait=${TOTAL_WAIT}s)"
}

echo "=== Sonnet 5 bench start $(date +%T) ==="
for T in T01 T02 T03 T04 T05 T06 T07 T08 T09 T10 T11; do
    call_task "$T"
done

echo ""
echo "=== Summary ==="
python3 <<'PYEOF'
import json, os
out_dir = "/root/.openclaw/workspace/test-suite-v2/responses-live-kr-sonnet5/kr__claude-sonnet-5"
model = "kr/claude-sonnet-5"
total_chars = 0
total_duration = 0
total_wait = 0
ok_count = 0
for i in range(1, 12):
    t = f"T{i:02d}"
    mp = os.path.join(out_dir, f"{t}.meta.json")
    if not os.path.exists(mp):
        print(f"{t}: NO META")
        continue
    with open(mp) as f:
        meta = json.load(f)
    s = meta.get("status", "?")
    d = meta.get("duration_s", 0)
    cl = meta.get("content_length", 0)
    tw = meta.get("total_wait_s", 0)
    usage = meta.get("usage", {})
    tokens = usage.get("total_tokens", "?")
    print(f"{t}: {s} | {d:.1f}s | {cl} chars | wait={tw}s | tokens={tokens}")
    if s == "ok":
        ok_count += 1
        total_chars += cl
        total_duration += d
    total_wait += tw
print(f"\nTotal: {ok_count}/11 ok | {total_duration:.1f}s active | {total_wait}s waited | {total_chars} chars")
PYEOF
echo "Done!"
