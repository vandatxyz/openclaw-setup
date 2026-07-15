#!/bin/bash
set -e

API="http://127.0.0.1:20132/api/v1/chat/completions"
DIR="/root/.openclaw/workspace/test-suite-v2/responses-live-antigravity/nesv__claude-opus-4-6-antigravity"
MODEL="nesv/claude-opus-4-6-antigravity"
SYSTEM_PROMPT="Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp."

for TASK in T01 T02 T03 T04 T05 T06 T07 T08 T09 T10 T11; do
  echo "=== Processing $TASK at $(date +%H:%M:%S) ==="
  
  PROMPT_FILE="/root/.openclaw/workspace/test-suite-v2/prompts/${TASK}.txt"
  PROMPT=$(cat "$PROMPT_FILE")
  
  # Escape the prompt for JSON
  PROMPT_JSON=$(echo "$PROMPT" | python3 -c "import json,sys; print(json.dumps(sys.stdin.read()))")
  SYSTEM_JSON=$(echo "$SYSTEM_PROMPT" | python3 -c "import json,sys; print(json.dumps(sys.stdin.read()))")
  
  # Mint JWT cookie
  AUTH_HEADER=$(python3 /root/.openclaw/workspace/scripts/_mint_cookie.py | tr -d '\n')
  
  ATTEMPT=0
  MAX_ATTEMPTS=3
  SUCCESS=0
  DURATION=0
  STATUS="unknown"
  USAGE="{}"
  CONTENT_LENGTH=0
  
  while [ $ATTEMPT -lt $MAX_ATTEMPTS ] && [ $SUCCESS -eq 0 ]; do
    ATTEMPT=$((ATTEMPT + 1))
    echo "  Attempt $ATTEMPT at $(date +%H:%M:%S)..."
    
    START_TIME=$(date +%s.%N)
    
    RESPONSE=$(curl -s -w "\n%{http_code}" --max-time 300 \
      "$API" \
      -H "Content-Type: application/json" \
      -H "Cookie: ${AUTH_HEADER}" \
      -d "{
        \"model\": \"${MODEL}\",
        \"messages\": [
          {\"role\": \"system\", \"content\": ${SYSTEM_JSON}},
          {\"role\": \"user\", \"content\": ${PROMPT_JSON}}
        ],
        \"temperature\": 0.2,
        \"top_p\": 1,
        \"max_tokens\": 8000,
        \"stream\": false
      }")
    
    END_TIME=$(date +%s.%N)
    DURATION=$(echo "$END_TIME - $START_TIME" | bc)
    
    HTTP_CODE=$(echo "$RESPONSE" | tail -1)
    BODY=$(echo "$RESPONSE" | sed '$d')
    
    if [ "$HTTP_CODE" = "200" ]; then
      CONTENT=$(echo "$BODY" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['choices'][0]['message']['content'])" 2>/dev/null || echo "")
      CONTENT_LENGTH=${#CONTENT}
      
      if [ -n "$CONTENT" ]; then
        SUCCESS=1
        STATUS="success"
        USAGE=$(echo "$BODY" | python3 -c "import json,sys; print(json.dumps(json.load(sys.stdin).get('usage',{})))" 2>/dev/null || echo "{}")
        
        # Save response content
        echo "$CONTENT" > "${DIR}/${TASK}.txt"
        
        # Save metadata
        python3 -c "
import json
meta = {
    'task': '${TASK}',
    'model': '${MODEL}',
    'status': '${STATUS}',
    'duration_s': ${DURATION},
    'usage': ${USAGE},
    'attempt': ${ATTEMPT},
    'content_length': ${CONTENT_LENGTH}
}
with open('${DIR}/${TASK}.meta.json', 'w') as f:
    json.dump(meta, f, indent=2)
"
        
        echo "  OK: $CONTENT_LENGTH chars, ${DURATION}s, attempt $ATTEMPT"
      else
        STATUS="empty_content"
        echo "  WARN: Empty content at $(date +%H:%M:%S), will retry..."
        sleep 8
      fi
    else
      STATUS="http_${HTTP_CODE}"
      echo "  FAIL: HTTP $HTTP_CODE at $(date +%H:%M:%S)"
      echo "  BODY: $(echo "$BODY" | head -c 200)"
      
      # Save error metadata
      python3 -c "
import json
meta = {
    'task': '${TASK}',
    'model': '${MODEL}',
    'status': '${STATUS}',
    'duration_s': ${DURATION},
    'usage': {},
    'attempt': ${ATTEMPT},
    'content_length': 0
}
with open('${DIR}/${TASK}.meta.json', 'w') as f:
    json.dump(meta, f, indent=2)
"
      
      # Only break on non-500 errors (500 means server issue, retry)
      if [ "$HTTP_CODE" != "500" ]; then
        break
      fi
      sleep 8
    fi
  done
  
  if [ $SUCCESS -eq 0 ] && [ "$STATUS" != "http_"* ]; then
    STATUS="all_attempts_failed"
    python3 -c "
import json
meta = {
    'task': '${TASK}',
    'model': '${MODEL}',
    'status': '${STATUS}',
    'duration_s': ${DURATION},
    'usage': {},
    'attempt': ${ATTEMPT},
    'content_length': 0
}
with open('${DIR}/${TASK}.meta.json', 'w') as f:
    json.dump(meta, f, indent=2)
"
    echo "  FAILED after $MAX_ATTEMPTS attempts"
  fi
  
  # Wait 2s between tasks
  if [ "$TASK" != "T11" ]; then
    sleep 2
  fi
done

echo "=== All tasks complete at $(date +%H:%M:%S) ==="

# Generate summary
python3 /root/.openclaw/workspace/test-suite-v2/summarize.py
