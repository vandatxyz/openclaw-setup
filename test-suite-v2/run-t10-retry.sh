#!/bin/bash
set -e

ENDPOINT="http://127.0.0.1:20131/api/v1/chat/completions"
MODEL="znf/claude-opus-4-8"
COOKIE_SCRIPT="/root/.openclaw/workspace/scripts/_mint_cookie.py"
PROMPT_FILE="/root/.openclaw/workspace/test-suite-v2/prompts/T10.txt"
OUT_TXT="/root/.openclaw/workspace/test-suite-v2/responses-live-znf/znf__claude-opus-4-8/T10.txt"
OUT_META="/root/.openclaw/workspace/test-suite-v2/responses-live-znf/znf__claude-opus-4-8/T10.meta.json"

PROMPT=$(cat "$PROMPT_FILE" | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")
SYSTEM=$(echo "Bạn là một AI được kiểm tra năng lực reasoning, coding, đọc hiểu yêu cầu và độ trung thực. Hãy trả lời chính xác, ngắn gọn vừa đủ, không đoán mò. Nếu thiếu dữ liệu, hãy nói rõ thiếu dữ liệu nào. Không bịa API, file, method, framework hoặc version không được cung cấp." | python3 -c "import sys,json; print(json.dumps(sys.stdin.read()))")

echo "Getting cookie..."
COOKIE=$(python3 "$COOKIE_SCRIPT" 2>/dev/null)

TMPFILE=$(mktemp)
START_TIME=$(date +%s.%N)
echo "Calling API with max_tokens=280000..."

HTTP_CODE=$(curl -s -w "%{http_code}" -o "$TMPFILE" \
  -X POST "$ENDPOINT" \
  -H "Content-Type: application/json" \
  -H "Cookie: $COOKIE" \
  -d "$(cat <<EOF
{
  "model": "$MODEL",
  "messages": [
    {"role": "system", "content": $SYSTEM},
    {"role": "user", "content": $PROMPT}
  ],
  "temperature": 0.2,
  "top_p": 1,
  "max_tokens": 280000,
  "stream": true
}
EOF
)" \
  --max-time 600)

END_TIME=$(date +%s.%N)
DURATION=$(echo "$END_TIME - $START_TIME" | bc -l)
echo "HTTP: $HTTP_CODE | Duration: ${DURATION}s"

if [ "$HTTP_CODE" = "200" ]; then
  python3 <<PYEOF
import json, re, datetime

content_parts = []
usage_data = {}
last_finish = None
with open('$TMPFILE') as f:
    for line in f:
        line = line.strip()
        if not line.startswith('data: '): continue
        d = line[6:]
        if d == '[DONE]': break
        try:
            chunk = json.loads(d)
            for c in chunk.get('choices', []):
                delta = c.get('delta', {})
                if delta.get('content'):
                    content_parts.append(delta['content'])
                if c.get('finish_reason'):
                    last_finish = c['finish_reason']
                if c.get('usage'):
                    usage_data = c['usage']
            if chunk.get('usage'):
                usage_data = chunk['usage']
        except: pass

full_content = ''.join(content_parts)
full_content = re.sub(r'^\s*<think>.*?</think>', '', full_content, flags=re.DOTALL).strip()

total_tokens = usage_data.get('total_tokens', '?')
print(f'Finish: {last_finish} | Content: {len(full_content)} chars | Tokens: {total_tokens}')

with open('$OUT_TXT', 'w') as f:
    f.write(full_content)

now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S %z')
with open('$OUT_META', 'w') as f:
    json.dump({
        'task': 'T10',
        'model': '$MODEL',
        'status': 'ok' if full_content else 'empty_content',
        'duration_s': $DURATION,
        'usage': usage_data,
        'attempt': 1,
        'content_length': len(full_content),
        'timestamp': now
    }, f, indent=2)
PYEOF
else
  echo "HTTP $HTTP_CODE"
  head -c 500 "$TMPFILE"
  echo
fi
rm -f "$TMPFILE"
echo "Done!"
