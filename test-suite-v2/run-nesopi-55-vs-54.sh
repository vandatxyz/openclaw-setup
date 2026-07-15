#!/bin/bash
set -u
WORKDIR="/root/.openclaw/workspace/test-suite-v2"
ENDPOINT="http://127.0.0.1:20132/api/v1/chat/completions"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."
COOKIE=$(python3 /root/.openclaw/workspace/scripts/_mint_cookie.py)
OUTROOT="$WORKDIR/responses-live-nesopi-55-vs-54"
mkdir -p "$OUTROOT"

declare -A MODELS=(
  ["N5"]="nes-opi/gpt-5.5"
  ["N4"]="nes-opi/gpt-5.4"
)
TASKS="${TASKS:-T01 T02 T03 T04 T05 T06 T07 T08 T09 T10 T11}"
ALIASES="${ALIASES:-N5 N4}"

run_test() {
  local ALIAS="$1"; local MODEL="$2"; local T="$3"
  local DIR="$OUTROOT/${MODEL//\//__}"
  mkdir -p "$DIR"
  local OUT="$DIR/$T.txt"
  local META="$DIR/$T.meta.json"
  local PROMPT=$(cat "$WORKDIR/prompts/$T.txt")
  local PAYLOAD=$(jq -n --arg model "$MODEL" --arg sys "$SYSTEM_PROMPT" --arg usr "$PROMPT" '{model:$model,temperature:0.2,top_p:1,max_tokens:8000,stream:false,messages:[{role:"system",content:$sys},{role:"user",content:$usr}]}')
  local START=$(date +%s)
  local RAW=$(curl -s -m 240 -X POST "$ENDPOINT" -H "Cookie: $COOKIE" -H "Content-Type: application/json" -d "$PAYLOAD")
  local DUR=$(($(date +%s)-START))
  local CONTENT=$(echo "$RAW" | jq -r '.choices[0].message.content // empty' 2>/dev/null)
  local USAGE=$(echo "$RAW" | jq -c '.usage // {}' 2>/dev/null)
  local ERR=$(echo "$RAW" | jq -r '.error.message // empty' 2>/dev/null)
  if [ -z "$CONTENT" ]; then
    printf 'ERROR: %s' "$RAW" > "$OUT"
    jq -n --arg task "$T" --arg model "$MODEL" --arg alias "$ALIAS" --arg status "error" --arg err "$ERR" --argjson dur "$DUR" '{task:$task,model:$model,alias:$alias,status:$status,duration_s:$dur,error:$err}' > "$META"
    echo "  $T-$ALIAS FAILED ($DUR s)"
    return 1
  fi
  printf '%s' "$CONTENT" > "$OUT"
  jq -n --arg task "$T" --arg model "$MODEL" --arg alias "$ALIAS" --arg status "ok" --argjson dur "$DUR" --argjson u "$USAGE" '{task:$task,model:$model,alias:$alias,status:$status,duration_s:$dur,usage:$u,error:null}' > "$META"
  echo "  $T-$ALIAS OK ($DUR s)"
}

echo "=== start $(date) ==="
for T in $TASKS; do
  echo "[$T]"
  for A in $ALIASES; do
    run_test "$A" "${MODELS[$A]}" "$T"
    sleep 2
  done
  sleep 2
done
python3 - <<'PY'
import json, pathlib
root=pathlib.Path('/root/.openclaw/workspace/test-suite-v2/responses-live-nesopi-55-vs-54')
out=[]
for meta in sorted(root.glob('*/*.meta.json')):
    out.append(json.loads(meta.read_text()))
(root/'summary.json').write_text(json.dumps(out, ensure_ascii=False, indent=2))
print(root/'summary.json')
PY
