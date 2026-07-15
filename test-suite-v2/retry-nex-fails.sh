#!/bin/bash
set -u
WORKDIR="/root/.openclaw/workspace/test-suite-v2"
ENDPOINT="http://127.0.0.1:20132/api/v1/chat/completions"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."
COOKIE=$(python3 /root/.openclaw/workspace/scripts/_mint_cookie.py)
MODEL="openrouter/nex-agi/nex-n2-pro:free"
DIR="$WORKDIR/responses-live-nex/openrouter__nex-agi__nex-n2-pro:free"
mkdir -p "$DIR"
for T in T09 T11; do
  PROMPT=$(cat "$WORKDIR/prompts/$T.txt")
  ok=0
  for attempt in 1 2 3 4 5 6; do
    PAYLOAD=$(jq -n --arg model "$MODEL" --arg sys "$SYSTEM_PROMPT" --arg usr "$PROMPT" '{model:$model,temperature:0.2,top_p:1,max_tokens:8000,stream:false,messages:[{role:"system",content:$sys},{role:"user",content:$usr}]}')
    START=$(date +%s)
    RAW=$(curl -s -m 300 -X POST "$ENDPOINT" -H "Cookie: $COOKIE" -H "Content-Type: application/json" -d "$PAYLOAD")
    DUR=$(($(date +%s)-START))
    CONTENT=$(echo "$RAW" | jq -r '.choices[0].message.content // empty' 2>/dev/null)
    if [ -n "$CONTENT" ]; then
      printf '%s' "$CONTENT" > "$DIR/$T.txt"
      USAGE=$(echo "$RAW" | jq -c '.usage // {}')
      jq -n --arg task "$T" --arg model "$MODEL" --arg status "ok" --argjson dur "$DUR" --argjson u "$USAGE" '{task:$task,model:$model,status:$status,duration_s:$dur,usage:$u,error:null}' > "$DIR/$T.meta.json"
      echo "  $T OK ($DUR s, attempt $attempt, ${#CONTENT} chars)"
      ok=1; break
    fi
    echo "  $T retry $attempt failed ($DUR s)"
    sleep 15
  done
  [ "$ok" -eq 0 ] && echo "  $T STILL FAILED"
done
echo "=== retry done ==="
