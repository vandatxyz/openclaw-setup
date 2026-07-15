#!/bin/bash
# Parallel check with timeout - run all models concurrently
API="http://127.0.0.1:20131"
TMPDIR="/tmp/nesv-check"
mkdir -p "$TMPDIR"
rm -f "$TMPDIR"/*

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
  out="$TMPDIR/$short.txt"
  
  (
    result=$(curl -s -w "\n%{http_code}" --max-time 10 -X POST "$API/v1/chat/completions" \
      -H "Content-Type: application/json" \
      -d "{\"model\":\"$model\",\"max_tokens\":5,\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}]}" 2>&1)
    code=$(echo "$result" | tail -1)
    body=$(echo "$result" | sed '$d')
    
    if [ "$code" = "200" ]; then
      echo "$body" | python3 -c "
import sys,json
try:
    d=json.loads(sys.stdin.read())
    if 'choices' in d: print('ALIVE')
    elif 'error' in d: print('DEAD' if 'No available' in d['error'].get('message','') else 'ERR')
    else: print('UNKNOWN')
except: print('PARSE_ERR')
" 2>&1 > "$out"
    else
      echo "$body" | python3 -c "
import sys,json
try:
    d=json.loads(sys.stdin.read())
    if 'error' in d:
        msg=d['error'].get('message','')
        if 'No available' in msg: print('DEAD')
        else: print('ERR')
    else: print('HTTP $code')
except: print('HTTP $code')
" 2>&1 > "$out"
    fi
  ) &
done

# Wait for all
wait

# Print results
echo "# 🩺 nesv/ Models Health Check"
echo "Generated: $(date '+%Y-%m-%d %H:%M:%S')"
echo ""
echo "| Model | Status |"
echo "|-------|--------|"

alive=0
dead=0
other=0

for f in "$TMPDIR"/*.txt; do
  model=$(basename "$f" .txt)
  status=$(cat "$f" 2>/dev/null || echo "TIMEOUT")
  
  case "$status" in
    "ALIVE") alive=$((alive+1)); echo "| $model | ✅ ALIVE |" ;;
    "DEAD")  dead=$((dead+1));   echo "| $model | ❌ DEAD (no accounts) |" ;;
    *)       other=$((other+1)); echo "| $model | ⚠️ $status |" ;;
  esac
done

echo ""
echo "**Summary:** $alive alive, $dead dead, $other other"
