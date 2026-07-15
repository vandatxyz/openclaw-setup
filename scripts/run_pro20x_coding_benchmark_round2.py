#!/usr/bin/env python3
import json
import subprocess
import time
from pathlib import Path

MODEL = 'nes-opi/gpt-5.5-pro20x'
COOKIE = subprocess.check_output([
    'python3', '/root/.openclaw/workspace/scripts/_mint_cookie.py'
], text=True).strip()
OUTDIR = Path('/root/.openclaw/workspace/output/pro20x-coding-benchmark-round2')
OUTDIR.mkdir(parents=True, exist_ok=True)

TESTS = [
    {
        'id': 'R2_T1',
        'title': 'Async race / duplicate fetch reasoning',
        'max_tokens': 1800,
        'prompt': '''Bạn đang được benchmark coding thực chiến. Trả lời bằng tiếng Việt. Format: Bug / vấn đề, Code sửa, Vì sao bug xảy ra, Edge cases / tradeoff.

Phân tích bug race condition sau và sửa theo hướng thực tế:

import asyncio
cache = {}

async def get_user(user_id, fetch_fn):
    if user_id in cache:
        return cache[user_id]
    data = await fetch_fn(user_id)
    cache[user_id] = data
    return data

Vấn đề: nếu 20 request cùng hỏi 1 user cùng lúc thì sao? Hãy sửa để tránh duplicate fetch. Nói ngắn gọn tradeoff của giải pháp.'''
    },
    {
        'id': 'R2_T2',
        'title': 'Shared mutable state bug in class',
        'max_tokens': 1600,
        'prompt': '''Tìm bug state/mutation và sửa code:

class SessionStore:
    sessions = {}

    def add(self, user_id, token):
        self.sessions[user_id] = token

    def remove(self, user_id):
        if user_id in self.sessions:
            del self.sessions[user_id]

    def all(self):
        return self.sessions

Giải thích vì sao bug nguy hiểm trong app web có nhiều instance object, rồi sửa theo hướng an toàn hơn.'''
    },
    {
        'id': 'R2_T3',
        'title': 'SQL/query logic + correctness',
        'max_tokens': 1800,
        'prompt': '''Có bảng orders(id, user_id, amount, status, created_at). Mục tiêu: lấy tổng doanh thu paid trong 30 ngày gần nhất, theo từng user, chỉ giữ user có tổng > 1000.

Query hiện tại:
SELECT user_id, amount
FROM orders
WHERE status = 'paid' AND created_at >= NOW() - INTERVAL 30 DAY
GROUP BY user_id
HAVING amount > 1000;

Hãy chỉ ra bug logic/SQL, viết lại query đúng, và nêu 2 edge cases / lưu ý thực tế.'''
    },
    {
        'id': 'R2_T4',
        'title': 'Refactor messy function',
        'max_tokens': 2200,
        'prompt': '''Refactor function sau cho dễ đọc, ít bug hơn, và vẫn giữ hành vi chính. Nêu bug tiềm ẩn nếu có.

def process(items, is_admin, active_only, q):
    out = []
    for x in items:
        if active_only:
            if not x.get('active'):
                continue
        if q:
            if q.lower() not in x.get('name','').lower() and q.lower() not in x.get('email','').lower():
                continue
        if is_admin:
            out.append({'id': x['id'], 'name': x.get('name'), 'email': x.get('email'), 'active': x.get('active'), 'role': x.get('role')})
        else:
            if x.get('role') != 'admin':
                out.append({'id': x['id'], 'name': x.get('name'), 'active': x.get('active')})
    out.sort(key=lambda z: z['name'])
    return out

Yêu cầu: refactor sạch hơn, nói rõ bug/rủi ro, complexity, và 2 test case quan trọng.'''
    },
    {
        'id': 'R2_T5',
        'title': 'Multi-step debug from symptoms',
        'max_tokens': 2000,
        'prompt': '''Một API `/reports/daily` đôi lúc trả chậm 8-12 giây. Log cho thấy:
- DB CPU tăng cao đúng thời điểm đó
- request count không tăng nhiều
- endpoint này join 3 bảng lớn rồi sort theo created_at DESC
- gần đây thêm filter optional `search`

Không có code cụ thể. Hãy đưa ra quy trình debug kỹ thuật hợp lý theo thứ tự ưu tiên, nêu 3 giả thuyết mạnh nhất, và cách xác minh từng giả thuyết. Đừng trả lời chung chung.'''
    },
    {
        'id': 'R2_T6',
        'title': 'Design + code tradeoff small system',
        'max_tokens': 2200,
        'prompt': '''Thiết kế ngắn gọn và viết pseudo/Python code cho rate limiter per-user: tối đa 100 request / 60 giây. Yêu cầu:
- giải thích chọn sliding window hay token bucket
- nêu tradeoff memory / accuracy / simplicity
- viết code Python mức vừa đủ
- nói cách triển khai nếu chạy nhiều server instance'''
    }
]

def call_model(prompt, max_tokens):
    p = subprocess.run([
        'python3', '/root/.openclaw/workspace/scripts/_probe_model.py',
        COOKIE, MODEL, prompt, str(max_tokens)
    ], text=True, capture_output=True)
    return (p.stdout or '') + (p.stderr or '')

results = []
for t in TESTS:
    attempts = []
    ok = False
    for attempt in range(1, 6):
        raw = call_model(t['prompt'], t['max_tokens'])
        attempts.append({'attempt': attempt, 'raw': raw})
        if 'TEXT:' in raw and 'ERR:' not in raw and 'HTTP ' not in raw:
            ok = True
            break
        time.sleep(8)
    rec = {'id': t['id'], 'title': t['title'], 'ok': ok, 'attempts': attempts}
    results.append(rec)
    (OUTDIR / f"{t['id']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2))

summary = {'model': MODEL, 'tests': results}
(OUTDIR / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
print(OUTDIR / 'summary.json')
