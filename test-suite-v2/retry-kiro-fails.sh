#!/bin/bash
set -euo pipefail
WORKDIR="/root/.openclaw/workspace/test-suite-v2"
ENDPOINT="http://127.0.0.1:20128/v1/chat/completions"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."
OUTDIR="$WORKDIR/responses-live-kiro-4models"

retry_one() {
  local model="$1" task="$2"
  local dir="$OUTDIR/${model//\//__}"
  local out="$dir/$task.txt"
  local meta="$dir/$task.meta.json"
  mkdir -p "$dir"
  local prompt payload raw content usage finish dur
  prompt=$(cat "$WORKDIR/prompts/$task.txt")
  payload=$(jq -n --arg model "$model" --arg sys "$SYSTEM_PROMPT" --arg usr "$prompt" \
    '{model:$model,temperature:0.2,top_p:1,max_tokens:8000,stream:false,messages:[{role:"system",content:$sys},{role:"user",content:$usr}]}' )
  for attempt in 4 5; do
    local start=$(date +%s)
    raw=$(curl -sS -m 300 -X POST "$ENDPOINT" -H 'Content-Type: application/json' -d "$payload" || true)
    dur=$(( $(date +%s) - start ))
    content=$(printf '%s' "$raw" | jq -r '.choices[0].message.content // empty' 2>/dev/null)
    usage=$(printf '%s' "$raw" | jq -c '.usage // {}' 2>/dev/null)
    finish=$(printf '%s' "$raw" | jq -r '.choices[0].finish_reason // empty' 2>/dev/null)
    if [ -n "$content" ]; then
      printf '%s\n' "$content" > "$out"
      jq -n --arg t "$task" --arg m "$model" --argjson dur "$dur" --arg finish "$finish" --argjson attempt "$attempt" --arg usage_json "${usage:-{}}" \
        '{task:$t, model:$m, duration_s:$dur, finish_reason:$finish, attempt:$attempt, usage_raw:$usage_json}' > "$meta"
      echo "OK $model $task retry_attempt=$attempt dur=${dur}s"
      return 0
    fi
    printf 'ERROR: %s\n' "$raw" > "$out"
    jq -n --arg t "$task" --arg m "$model" --argjson dur "$dur" --arg raw "$raw" --argjson attempt "$attempt" \
      '{task:$t, model:$m, duration_s:$dur, error_raw:$raw, attempt:$attempt}' > "$meta"
    echo "FAIL $model $task retry_attempt=$attempt dur=${dur}s"
    sleep 10
  done
  return 1
}

retry_one 'kiro/claude-opus-4.7' T02
retry_one 'kiro/claude-opus-4.7' T06
retry_one 'kiro/claude-opus-4.7' T09
retry_one 'kiro/claude-opus-4.7' T11
retry_one 'kiro/claude-opus-4.7-thinking' T02
retry_one 'kiro/claude-opus-4.7-thinking' T04
retry_one 'kiro/claude-opus-4.7-thinking' T05
retry_one 'kiro/claude-opus-4.7-thinking' T06
retry_one 'kiro/claude-opus-4.7-thinking' T07
retry_one 'kiro/claude-opus-4.8' T01
retry_one 'kiro/claude-opus-4.8' T02
retry_one 'kiro/claude-opus-4.8' T03
retry_one 'kiro/claude-opus-4.8' T04
retry_one 'kiro/claude-opus-4.8' T06
retry_one 'kiro/claude-opus-4.8-thinking' T02
retry_one 'kiro/claude-opus-4.8-thinking' T05
