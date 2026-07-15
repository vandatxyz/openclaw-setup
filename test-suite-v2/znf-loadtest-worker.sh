#!/bin/bash
# One worker: loop calling znf/claude-opus-4-8 continuously until DEADLINE.
# Rotates task types: văn / thơ / toán. Logs one CSV line per request.
# Usage: bash znf-loadtest-worker.sh <worker_id> <deadline_epoch> <logfile>
WID="$1"
DEADLINE="$2"
LOGFILE="$3"

ENDPOINT="http://127.0.0.1:20131/api/v1/chat/completions"
MODEL="znf/claude-opus-4-8"
COOKIE_SCRIPT="/root/.openclaw/workspace/scripts/_mint_cookie.py"
SYSTEM="Bạn là trợ lý tiếng Việt. Trả lời gọn, đúng trọng tâm."

# Pool of real tasks (văn / thơ / toán)
declare -a PROMPTS=(
"Viết một đoạn văn 120 từ tả cảnh hoàng hôn trên biển miền Trung."
"Làm một bài thơ lục bát 4 câu về mùa thu Hà Nội."
"Giải phương trình bậc hai 2x^2 - 5x + 2 = 0 và trình bày các bước."
"Viết đoạn văn nghị luận 150 từ về lợi ích của việc đọc sách."
"Làm bài thơ 5 chữ, 8 dòng, chủ đề tình bạn."
"Tính tổng các số chẵn từ 1 đến 100, ghi rõ công thức và kết quả."
"Viết một mở bài hay cho bài văn tả người mẹ."
"Sáng tác 4 câu thơ thất ngôn tứ tuyệt về dòng sông quê hương."
"Một cửa hàng giảm giá 15%, sau đó giảm thêm 10% trên giá đã giảm. Hỏi tổng phần trăm giảm thực tế so với giá gốc? Trình bày phép tính."
"Viết đoạn văn 100 từ kể về một kỷ niệm đáng nhớ ngày khai trường."
)
NP=${#PROMPTS[@]}
i=0

while [ "$(date +%s)" -lt "$DEADLINE" ]; do
    PROMPT="${PROMPTS[$((i % NP))]}"
    i=$((i+1))
    COOKIE=$(python3 "$COOKIE_SCRIPT" 2>/dev/null)
    REQ_START=$(date +%s.%N)
    TS=$(date "+%H:%M:%S")
    TMPFILE=$(mktemp)

    PJSON=$(printf '%s' "$PROMPT" | python3 -c "import sys,json;print(json.dumps(sys.stdin.read()))")

    HTTP_CODE=$(curl -s -w "%{http_code}" -o "$TMPFILE" \
        -X POST "$ENDPOINT" \
        -H "Content-Type: application/json" \
        -H "Cookie: $COOKIE" \
        -d "{\"model\":\"$MODEL\",\"messages\":[{\"role\":\"system\",\"content\":\"$SYSTEM\"},{\"role\":\"user\",\"content\":$PJSON}],\"temperature\":0.4,\"max_tokens\":4000,\"stream\":true}" \
        --max-time 180)

    REQ_END=$(date +%s.%N)
    LATENCY=$(echo "$REQ_END - $REQ_START" | bc -l)

    PARSE=$(python3 -c "
import json,sys,re
parts=[]; finish=None; usage={}
try:
    with open('$TMPFILE') as f:
        for line in f:
            line=line.strip()
            if not line.startswith('data: '): continue
            d=line[6:]
            if d=='[DONE]': break
            try:
                ch=json.loads(d)
                for c in ch.get('choices',[]):
                    if c.get('delta',{}).get('content'): parts.append(c['delta']['content'])
                    if c.get('finish_reason'): finish=c['finish_reason']
                if ch.get('usage'): usage=ch['usage']
            except: pass
except: pass
full=''.join(parts)
full=re.sub(r'^\s*<think>.*?</think>','',full,flags=re.DOTALL).strip()
print(f\"{len(full)}|{finish}|{usage.get('completion_tokens','')}|{usage.get('total_tokens','')}\")
" 2>/dev/null)

    CLEN=$(echo "$PARSE" | cut -d'|' -f1)
    FINISH=$(echo "$PARSE" | cut -d'|' -f2)
    CTOK=$(echo "$PARSE" | cut -d'|' -f3)
    TTOK=$(echo "$PARSE" | cut -d'|' -f4)
    [ -z "$CLEN" ] && CLEN=0

    if [ "$HTTP_CODE" = "200" ] && [ "$CLEN" -gt 0 ]; then
        STATUS="ok"
    elif [ "$HTTP_CODE" = "200" ]; then
        STATUS="empty"
    else
        STATUS="http_${HTTP_CODE}"
    fi

    printf "%s,%s,%.2f,%s,%s,%s,%s,%s,%s\n" \
        "$WID" "$TS" "$LATENCY" "$HTTP_CODE" "$STATUS" "$CLEN" "$FINISH" "$CTOK" "$TTOK" >> "$LOGFILE"
    rm -f "$TMPFILE"
done
