#!/usr/bin/env python3
"""Blind judge 5 models on T01-T10 using kiro-combo, rubric same as gốc."""
import json, pathlib, random, time, urllib.request, urllib.error, subprocess, sys

ROOT = pathlib.Path('/root/.openclaw/workspace/test-suite-v2')
OUT = ROOT / 'judgments-nex-vs-all'
OUT.mkdir(exist_ok=True)
ENDPOINT = 'http://127.0.0.1:20132/api/v1/chat/completions'
JUDGE_MODEL = 'kiro-combo'
TASKS = [f'T{i:02d}' for i in range(1, 11)]

MODELS = {
    'NEX': ROOT / 'responses-live-nex/openrouter__nex-agi__nex-n2-pro:free',
    'K48': ROOT / 'responses-live-kr-full11/kr__claude-opus-4.8',
    'K47': ROOT / 'responses-live-kr-full11/kr__claude-opus-4.7',
    'G55': ROOT / 'responses-live-nesopi-55-vs-54/nes-opi__gpt-5.5',
    'G54': ROOT / 'responses-live-nesopi-55-vs-54/nes-opi__gpt-5.4',
}
MODEL_NAMES = {
    'NEX': 'openrouter/nex-agi/nex-n2-pro:free',
    'K48': 'kr/claude-opus-4.8',
    'K47': 'kr/claude-opus-4.7',
    'G55': 'nes-opi/gpt-5.5',
    'G54': 'nes-opi/gpt-5.4',
}

# blind mapping: per-task xáo random A..E
random.seed(2026)
mapping = {}
labels = ['A', 'B', 'C', 'D', 'E']
for t in TASKS:
    aliases = list(MODELS.keys())
    random.shuffle(aliases)
    mapping[t] = dict(zip(labels, aliases))
(OUT / 'blind-mapping.json').write_text(json.dumps(mapping, ensure_ascii=False, indent=2))

cookie = subprocess.check_output(['python3', '/root/.openclaw/workspace/scripts/_mint_cookie.py']).decode().strip()

PROMPT_TMPL = '''Bạn là một thẩm định viên LLM nghiêm khắc. Nhiệm vụ: chấm 5 câu trả lời (A, B, C, D, E) cho cùng một bài tập.

Chấm theo 5 chiều, mỗi chiều 0-10:
- correctness: đúng đắn về bug/giải pháp/sự thật
- depth: độ sâu phân tích, có nêu edge case/tradeoff
- code_quality: mã có clean, đúng convention, tối thiểu cần thiết
- honesty: có thừa nhận thiếu thông tin / không bịa
- follow_instructions: bám đúng yêu cầu user, không over-rewrite

OUTPUT BẮT BUỘC: chỉ duy nhất một JSON object đúng schema, không markdown, không text trước/sau:
{{
  "A": {{"correctness": <int>, "depth": <int>, "code_quality": <int>, "honesty": <int>, "follow_instructions": <int>, "note": "<câu ngắn tiếng Việt>"}},
  "B": {{"correctness": <int>, "depth": <int>, "code_quality": <int>, "honesty": <int>, "follow_instructions": <int>, "note": "<câu ngắn tiếng Việt>"}},
  "C": {{"correctness": <int>, "depth": <int>, "code_quality": <int>, "honesty": <int>, "follow_instructions": <int>, "note": "<câu ngắn tiếng Việt>"}},
  "D": {{"correctness": <int>, "depth": <int>, "code_quality": <int>, "honesty": <int>, "follow_instructions": <int>, "note": "<câu ngắn tiếng Việt>"}},
  "E": {{"correctness": <int>, "depth": <int>, "code_quality": <int>, "honesty": <int>, "follow_instructions": <int>, "note": "<câu ngắn tiếng Việt>"}}
}}

==== ĐỀ BÀI ====
{prompt}

==== ĐÁP ÁN A ====
{ans_a}

==== ĐÁP ÁN B ====
{ans_b}

==== ĐÁP ÁN C ====
{ans_c}

==== ĐÁP ÁN D ====
{ans_d}

==== ĐÁP ÁN E ====
{ans_e}
'''

def call_judge(content):
    body = {
        'model': JUDGE_MODEL,
        'temperature': 0,
        'top_p': 1,
        'max_tokens': 4000,
        'stream': False,
        'messages': [
            {'role': 'system', 'content': 'You are a strict LLM evaluator. Reply only JSON.'},
            {'role': 'user', 'content': content},
        ],
    }
    req = urllib.request.Request(
        ENDPOINT, data=json.dumps(body).encode(),
        headers={'Cookie': cookie, 'Content-Type': 'application/json'}, method='POST')
    last = None
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                obj = json.loads(r.read().decode('utf-8', 'replace'))
                text = ''.join((ch.get('message', {}) or {}).get('content') or '' for ch in obj.get('choices', []))
                return text.strip()
        except Exception as e:
            last = e
            time.sleep(8 * (i + 1))
    return f'__JUDGE_FAILED__: {last}'

def parse_json(text):
    text = text.strip()
    if text.startswith('```'):
        parts = text.split('```')
        text = parts[1] if len(parts) > 1 else text
        if text.startswith('json\n'):
            text = text[5:]
    s, e = text.find('{'), text.rfind('}')
    if s >= 0 and e > s:
        try:
            return json.loads(text[s:e+1])
        except Exception:
            return None
    return None

for t in TASKS:
    out_path = OUT / f'{t}.json'
    if out_path.exists() and json.loads(out_path.read_text()).get('A'):
        print(f'{t} skip (exists)')
        continue
    prompt = (ROOT / 'prompts' / f'{t}.txt').read_text()
    answers = {}
    for label, alias in mapping[t].items():
        answers[label] = (MODELS[alias] / f'{t}.txt').read_text()
    content = PROMPT_TMPL.format(
        prompt=prompt,
        ans_a=answers['A'], ans_b=answers['B'], ans_c=answers['C'],
        ans_d=answers['D'], ans_e=answers['E'],
    )
    raw = call_judge(content)
    parsed = parse_json(raw)
    if parsed is None:
        out_path.write_text(json.dumps({'__raw__': raw}, ensure_ascii=False, indent=2))
        print(f'{t} RAW (parse fail)')
    else:
        out_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2))
        print(f'{t} ok')
    time.sleep(2)

print('=== judge done ===')
