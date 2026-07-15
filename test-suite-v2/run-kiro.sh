#!/bin/bash
# Test runner for Kiro Opus 4.7 / 4.8 — non-stream JSON output
# Aliases: O7 = kr/claude-opus-4.7, O8 = kr/claude-opus-4.8

WORKDIR="/root/.openclaw/workspace/test-suite-v2"
ENDPOINT="http://127.0.0.1:20128/v1/chat/completions"
KEY="${ROUTER_KEY:-***}"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."

declare -A MODELS=(
  ["O7"]="kr/claude-opus-4.7"
  ["O8"]="kr/claude-opus-4.8"
)

run_test() {
  local ALIAS="$1"
  local MODEL="$2"
  local T="$3"
  local OUT="$WORKDIR/responses/${T}-${ALIAS}.txt"

  if [ -f "$OUT" ] && [ -s "$OUT" ] && ! grep -q "^ERROR:" "$OUT"; then
    echo "  $T-$ALIAS already done, skip"
    return 0
  fi

  local PROMPT=$(cat "$WORKDIR/prompts/$T.txt")
  local PAYLOAD=$(jq -n \
    --arg model "$MODEL" \
    --arg sys "$SYSTEM_PROMPT" \
    --arg usr "$PROMPT" \
    '{model: $model, temperature: 0.2, top_p: 1, max_tokens: 6000, stream: false, messages: [{role: "system", content: $sys}, {role: "user", content: $usr}]}')

  local START=$(date +%s)
  local RAW=$(curl -s -m 180 -X POST "$ENDPOINT" \
    -H "Authorization: Bearer $KEY" \
    -H "Content-Type: application/json" \
    -d "$PAYLOAD")
  local DUR=$(($(date +%s) - START))

  local CONTENT=$(echo "$RAW" | jq -r '.choices[0].message.content // empty' 2>/dev/null)

  if [ -z "$CONTENT" ]; then
    echo "ERROR: $RAW" > "$OUT"
    echo "  $T-$ALIAS FAILED ($DUR s)"
    return 1
  fi

  echo "$CONTENT" > "$OUT"
  local CHARS=${#CONTENT}
  echo "  $T-$ALIAS OK ($DUR s, $CHARS chars)"
}

run_pair() {
  local T="$1"
  run_test "O7" "${MODELS[O7]}" "$T" &
  run_test "O8" "${MODELS[O8]}" "$T" &
  wait
}

echo "=== Kiro bench start $(date +%T) ==="
for T in T01 T02 T03 T04 T05 T06 T07 T08; do
  echo "[$T]"
  run_pair "$T"
done

echo ""
echo "=== Files ==="
ls -la "$WORKDIR/responses/"*-O7.txt "$WORKDIR/responses/"*-O8.txt 2>/dev/null
echo "=== Done $(date +%T) ==="
