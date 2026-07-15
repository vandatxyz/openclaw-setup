#!/bin/bash
# Check all nesv/ models on 9router blue

API="http://127.0.0.1:20131"

# Get model list
MODELS=$(curl -s "$API/v1/models" | python3 -c "
import sys,json
data = json.load(sys.stdin)
for m in data['data']:
    if m['id'].startswith('nesv/'):
        print(m['id'])
")

echo "$MODELS" | while IFS= read -r model; do
  short=$(echo "$model" | sed 's/nesv\///')
  
  # Try OpenAI format
  result=$(curl -s -w "\n%{http_code}" -X POST "$API/v1/chat/completions" \
    -H "Content-Type: application/json" \
    -d "{\"model\":\"$model\",\"max_tokens\":5,\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}]}" 2>&1)
  
  code=$(echo "$result" | tail -1)
  body=$(echo "$result" | sed '$d')
  
  if [ "$code" = "200" ]; then
    status=$(echo "$body" | python3 -c "
import sys,json
try:
    d=json.loads(sys.stdin.read())
    if 'choices' in d: print('ALIVE')
    elif 'error' in d: print('DEAD' if 'No available' in d['error'].get('message','') else f'ERR: {d[\"error\"][\"message\"][:50]}')
    else: print('UNKNOWN')
except: print('PARSE_ERR')
" 2>&1)
  else
    status=$(echo "$body" | python3 -c "
import sys,json
try:
    d=json.loads(sys.stdin.read())
    if 'error' in d:
        msg=d['error'].get('message','')
        if 'No available' in msg: print('DEAD')
        else: print(f'HTTP $code: {msg[:60]}')
    else: print(f'HTTP $code')
except: print(f'HTTP $code (unparseable)')
" 2>&1)
  fi
  
  echo "$short | $status"
done
