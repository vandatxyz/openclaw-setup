#!/bin/bash
set -u
WORKDIR="/root/.openclaw/workspace/test-suite-v2"
ENDPOINT="http://127.0.0.1:20132/api/v1/chat/completions"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."
COOKIE=$(python3 /root/.openclaw/workspace/scripts/_mint_cookie.py)
MODEL="openrouter/nex-agi/nex-n2-pro:free"
DIR="$WORKDIR/responses-live-nex/${MODEL//\//__}"
mkdir -p "$DIR"
TASKS="${TASKS:-T01 T02 T03 T04 T05 T06 T07 T08 T09 T10 T11}"
MAX_RETRIES=2

run_test() {
  local T="$1"
  local OUT="$DIR/$T.txt"
  local META="$DIR/$T.meta.json"
  if [ -f "$OUT" ] && [ -s "$OUT" ] && ! grep -q '^ERROR:' "$OUT"; then
    echo "  $T exists, skip"; return 0
  fi
  local PROMPT=$(cat "$WORKDIR/prompts/$T.txt")
  local PAYLOAD=$(jq -n --arg model "$MODEL" --arg sys "$SYSTEM_PROMPT" --arg usr "$PROMPT" '{model:$model,temperature:0.2,top_p:1,max_tokens:8000,stream:false,messages:[{role:"system",content:$sys},{role:"user",content:$usr}]}')
  local attempt=0
  while [ "$attempt" -le "$MAX_RETRIES" ]; do
    attempt=$((attempt+1))
    local START=$(date +%s)
    local RAW=$(curl -s -m 240 -X POST "$ENDPOINT" -H "Cookie: $COOKIE" -H "Content-Type: application/json" -d "$PAYLOAD")
    local DUR=$(($(date +%s)-START))
    local CONTENT=$(echo "$RAW" | jq -r '.choices[0].message.content // empty' 2>/dev/null)
    local USAGE=$(echo "$RAW" | jq -c '.usage // {}' 2>/dev/null)
    if [ -n "$CONTENT" ]; then
      printf '%s' "$CONTENT" > "$OUT"
      jq -n --arg task "$T" --arg model "$MODEL" --argjson dur "$DUR" --argjson u "$USAGE" --argjson attempt "$attempt" '{task:$task,model:$model,status:"ok",duration_s:$dur,usage:$u,attempt:$attempt}' > "$META"
      echo "  $T OK ($DUR s, attempt $attempt, ${#CONTENT} chars)"
      return 0
    fi
    echo "  $T retry $attempt failed"
    sleep 8
  done
  printf 'ERROR: %s' "$RAW" > "$OUT"
  echo "  $T FAILED"
  return 1
}

echo "=== NEX bench start $(date '+%F %T') ==="
for T in $TASKS; do
  echo "[$T]"
  run_test "$T"
  sleep 2
done
echo "=== NEX done $(date '+%F %T') ==="
