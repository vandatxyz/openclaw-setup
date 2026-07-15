#!/bin/bash
set -u
WORKDIR="/root/.openclaw/workspace/test-suite-v2"
ENDPOINT="http://127.0.0.1:20128/v1/chat/completions"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."
OUTDIR="$WORKDIR/responses-live-kiro-4models"
mkdir -p "$OUTDIR"

declare -A MODELS=(
  [K48]="kiro/claude-opus-4.8"
  [K48T]="kiro/claude-opus-4.8-thinking"
  [K47]="kiro/claude-opus-4.7"
  [K47T]="kiro/claude-opus-4.7-thinking"
)
ALIASES="${ALIASES:-K48 K48T K47 K47T}"
TASKS="${TASKS:-T01 T02 T03 T04 T05 T06 T07 T08 T09 T10 T11}"
MAX_RETRIES="${MAX_RETRIES:-2}"
SLEEP_BETWEEN_RETRIES="${SLEEP_BETWEEN_RETRIES:-8}"

run_once() {
  local alias="$1" model="$2" task="$3" out="$4" meta="$5" attempt="$6"
  local prompt payload raw dur content usage finish_reason
  prompt=$(cat "$WORKDIR/prompts/$task.txt")
  payload=$(jq -n \
    --arg model "$model" \
    --arg sys "$SYSTEM_PROMPT" \
    --arg usr "$prompt" \
    '{model: $model, temperature: 0.2, top_p: 1, max_tokens: 8000, stream: false, messages: [{role: "system", content: $sys}, {role: "user", content: $usr}]}')
  local start=$(date +%s)
  raw=$(curl -sS -m 300 -X POST "$ENDPOINT" -H 'Content-Type: application/json' -d "$payload" || true)
  dur=$(( $(date +%s) - start ))
  content=$(printf '%s' "$raw" | jq -r '.choices[0].message.content // empty' 2>/dev/null)
  usage=$(printf '%s' "$raw" | jq -c '.usage // {}' 2>/dev/null)
  finish_reason=$(printf '%s' "$raw" | jq -r '.choices[0].finish_reason // empty' 2>/dev/null)

  if [ -n "$content" ]; then
    printf '%s\n' "$content" > "$out"
    jq -n --arg t "$task" --arg a "$alias" --arg m "$model" --argjson dur "$dur" --argjson u "${usage:-{}}" --arg finish "$finish_reason" --argjson attempt "$attempt" \
      '{task:$t, alias:$a, model:$m, duration_s:$dur, usage:$u, finish_reason:$finish, attempt:$attempt}' > "$meta"
    echo "  $task-$alias OK ($dur s, attempt $attempt, ${#content} chars)"
    return 0
  fi

  printf 'ERROR: %s\n' "$raw" > "$out"
  jq -n --arg t "$task" --arg a "$alias" --arg m "$model" --argjson dur "$dur" --arg raw "$raw" --argjson attempt "$attempt" \
    '{task:$t, alias:$a, model:$m, duration_s:$dur, error_raw:$raw, attempt:$attempt}' > "$meta"
  echo "  $task-$alias FAILED ($dur s, attempt $attempt)"
  return 1
}

run_test() {
  local alias="$1" model="$2" task="$3"
  local model_dir="$OUTDIR/${model//\//__}"
  mkdir -p "$model_dir"
  local out="$model_dir/$task.txt"
  local meta="$model_dir/$task.meta.json"

  if [ -f "$out" ] && [ -s "$out" ] && ! grep -q '^ERROR:' "$out"; then
    echo "  $task-$alias exists, skip"
    return 0
  fi

  local attempt=0
  while [ "$attempt" -le "$MAX_RETRIES" ]; do
    attempt=$((attempt + 1))
    run_once "$alias" "$model" "$task" "$out" "$meta" "$attempt" && return 0
    if [ "$attempt" -le "$MAX_RETRIES" ]; then
      sleep "$SLEEP_BETWEEN_RETRIES"
    fi
  done
  return 1
}

run_quad() {
  local task="$1"
  for alias in $ALIASES; do
    run_test "$alias" "${MODELS[$alias]}" "$task" &
  done
  wait
}

echo "=== Kiro 4x11 bench start $(date '+%F %T') ==="
for task in $TASKS; do
  echo "[$task]"
  run_quad "$task"
done
echo "=== Kiro 4x11 done $(date '+%F %T') ==="
