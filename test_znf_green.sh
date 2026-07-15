#!/bin/sh
JWT_SECRET=$(cat /var/lib/docker/volumes/9router_custom_9router-data/_data/jwt-secret)
HEADER_B64=$(printf '{"alg":"HS256","typ":"JWT"}' | base64 -w0 | tr '+/' '-_' | tr -d '=')
PAYLOAD_B64=$(printf '{"role":"admin"}' | base64 -w0 | tr '+/' '-_' | tr -d '=')
SIG=$(printf '%s' "${HEADER_B64}.${PAYLOAD_B64}" | openssl dgst -sha256 -hmac "$JWT_SECRET" -binary | base64 -w0 | tr '+/' '-_' | tr -d '=')
JWT="${HEADER_B64}.${PAYLOAD_B64}.${SIG}"

MODELS="
znf/claude-opus-4-8
znf/claude-opus-4-8-lite
znf/claude-opus-4-7
znf/claude-opus-4-6
znf/claude-sonnet-4-6
znf/claude-sonnet-4-5-lite
znf/claude-haiku-4-5
znf/google/gemini-2.5-flash
znf/gemini/google/gemini-3-flash
znf/gemini/google/gemini-3-flash-live
znf/gemini/google/gemini-3.1-flash-lite
znf/gemini/google/gemini-3.1-pro
znf/gemini/google/gemini-3.5-flash
znf/google/gemma-4-31b-it
znf/z-ai/glm-5.1
znf/glm-5.1
znf/moonshotai/kimi-k2.6
znf/openai/gpt-oss-120b
znf/deepseek-ai/deepseek-v4-flash
znf/deepseek-ai/deepseek-v4-pro
znf/qwen/qwen3.5-397b-a17b
znf/minimaxai/minimax-m3
"

OK_COUNT=0
THINK_COUNT=0
ERROR_COUNT=0

for model in $MODELS; do
  RESP=$(curl -s -m 25 -X POST http://127.0.0.1:20132/api/v1/chat/completions \
    -H "Content-Type: application/json" \
    -H "Cookie: auth_token=${JWT}" \
    -d "{\"model\":\"$model\",\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}],\"max_tokens\":20}")

  if echo "$RESP" | grep -q '"content"'; then
    echo "OK $model"
    OK_COUNT=$((OK_COUNT + 1))
  elif echo "$RESP" | grep -q '<think>'; then
    echo "THINK $model"
    THINK_COUNT=$((THINK_COUNT + 1))
  elif echo "$RESP" | grep -q 'ReferenceError'; then
    echo "CRASH $model"
    ERROR_COUNT=$((ERROR_COUNT + 1))
  elif echo "$RESP" | grep -q '"error"'; then
    ERR=$(echo "$RESP" | grep -o '"message":"[^"]*"' | head -1)
    echo "ERR $model $ERR"
    ERROR_COUNT=$((ERROR_COUNT + 1))
  else
    echo "FAIL $model $(echo "$RESP" | head -c 80)"
    ERROR_COUNT=$((ERROR_COUNT + 1))
  fi
done

echo ""
echo "=== SUMMARY ==="
echo "OK=$OK_COUNT THINK=$THINK_COUNT ERR=$ERROR_COUNT"
