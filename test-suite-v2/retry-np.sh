#!/bin/bash
# Sequential retry for failing NP tasks with backoff
WORKDIR="/root/.openclaw/workspace/test-suite-v2"
ENDPOINT="http://127.0.0.1:20132/api/v1/chat/completions"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."
COOKIE=$(python3 /root/.openclaw/workspace/scripts/_mint_cookie.py)
MODEL="nes-opi/gpt-5.5-pro20x"
ALIAS="NP"

retry_one() {
  local T="$1"
  local OUT="$WORKDIR/responses/${T}-${ALIAS}.txt"
  local META="$WORKDIR/responses/${T}-${ALIAS}.meta.json"
  rm -f "$OUT" "$META"

  local PROMPT
  PROMPT=$(cat "$WORKDIR/prompts/$T.txt")
  local PAYLOAD
  PAYLOAD=$(jq -n \
    --arg model "$MODEL" --arg sys "$SYSTEM_PROMPT" --arg usr "$PROMPT" \
    '{model:$model,temperature:0.2,top_p:1,max_tokens:6000,stream:false,messages:[{role:"system",content:$sys},{role:"user",content:$usr}]}')

  for attempt in 1 2 3; do
    local START=$(date +%s)
    local RAW
    RAW=$(curl -s -m 240 -X POST "$ENDPOINT" \
      -H "Cookie: $COOKIE" -H "Content-Type: application/json" \
      -d "$PAYLOAD")
    local DUR=$(($(date +%s) - START))
    local CONTENT
    CONTENT=$(echo "$RAW" | jq -r '.choices[0].message.content // empty' 2>/dev/null)
    if [ -n "$CONTENT" ]; then
      local USAGE
      USAGE=$(echo "$RAW" | jq -c '.usage // {}' 2>/dev/null)
      printf '%s' "$CONTENT" > "$OUT"
      jq -n --arg t "$T" --arg a "$ALIAS" --arg m "$MODEL" --argjson dur "$DUR" --argjson u "$USAGE" \
        '{task:$t,alias:$a,model:$m,duration_s:$dur,usage:$u}' > "$META"
      echo "  $T-$ALIAS OK (attempt $attempt, ${DUR}s, ${#CONTENT} chars)"
      return 0
    fi
    echo "  $T-$ALIAS attempt $attempt failed (${DUR}s); sleeping ..."
    sleep $((attempt * 30))
  done
  echo "ERROR after 3 attempts: $RAW" > "$OUT"
  echo "  $T-$ALIAS GAVE UP"
  return 1
}

for T in T03 T04 T05 T06 T07 T08; do
  echo "[$T]"
  retry_one "$T"
  sleep 5
done

echo
echo '=== final NP status ==='
for f in /root/.openclaw/workspace/test-suite-v2/responses/T*-NP.txt; do
  if grep -q '^ERROR' "$f" 2>/dev/null; then echo "ERR  $(basename $f)"; else
    sz=$(wc -c<"$f"); echo "OK   $(basename $f) ($sz bytes)"
  fi
done
