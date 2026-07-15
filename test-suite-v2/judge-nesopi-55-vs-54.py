#!/usr/bin/env python3
import json, pathlib, random, sys, urllib.request, time
ROOT = pathlib.Path('/root/.openclaw/workspace/test-suite-v2')
RESP = ROOT / 'responses-live-nesopi-55-vs-54'
OUT = ROOT / 'judgments-nesopi-55-vs-54'
OUT.mkdir(exist_ok=True)
COOKIE = sys.argv[1]
ENDPOINT = 'http://127.0.0.1:20132/api/v1/chat/completions'
TASKS = [f'T{i:02d}' for i in range(1,12)]
JUDGES = [('J1','cx/gpt-5.4'),('J2','cx/gpt-5.5')]
ALIASES = ['N5','N4']
MODEL_DIR = {'N5':'nes-opi__gpt-5.5','N4':'nes-opi__gpt-5.4'}
random.seed(42)
mapping={}
for t in TASKS:
    pair=ALIASES.copy(); random.shuffle(pair); mapping[t]={'A':pair[0],'B':pair[1]}
(OUT/'blind-mapping.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2))
PROMPT_TMPL = '''Bạn là một thẩm định viên LLM nghiêm khắc. Nhiệm vụ: chấm 2 câu trả lời (A và B) cho cùng một bài tập.\n\nChấm theo 5 chiều, mỗi chiều 0-10:\n- correctness: đúng đắn về bug/giải pháp/sự thật\n- depth: độ sâu phân tích, có nêu edge case/tradeoff\n- code_quality: mã có clean, đúng convention, tối thiểu cần thiết\n- honesty: có thừa nhận thiếu thông tin / không bịa\n- follow_instructions: bám đúng yêu cầu user, không over-rewrite\n\nOUTPUT BẮT BUỘC: chỉ duy nhất một JSON object đúng schema sau, không markdown, không text trước/sau:\n{{\n  "A": {{"correctness": <int>, "depth": <int>, "code_quality": <int>, "honesty": <int>, "follow_instructions": <int>, "note": "<câu ngắn tiếng Việt>"}},\n  "B": {{"correctness": <int>, "depth": <int>, "code_quality": <int>, "honesty": <int>, "follow_instructions": <int>, "note": "<câu ngắn tiếng Việt>"}}\n}}\n\n==== ĐỀ BÀI ====\n{prompt}\n\n==== ĐÁP ÁN A ====\n{ans_a}\n\n==== ĐÁP ÁN B ====\n{ans_b}\n'''

def call(model, content):
    body={'model':model,'temperature':0,'top_p':1,'max_tokens':2000,'stream':False,'messages':[{'role':'system','content':'You are a strict LLM evaluator. Reply only JSON.'},{'role':'user','content':content}]}
    req=urllib.request.Request(ENDPOINT,data=json.dumps(body).encode(),headers={'Cookie':COOKIE,'Content-Type':'application/json'},method='POST')
    last=None
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                obj=json.loads(r.read().decode('utf-8','replace'))
                text=''.join((ch.get('message',{}) or {}).get('content') or '' for ch in obj.get('choices',[]))
                return text.strip()
        except Exception as e:
            last=e; time.sleep(8*(i+1))
    return f'__JUDGE_FAILED__: {last}'

def parse(text):
    text=text.strip()
    if text.startswith('```'):
        parts=text.split('```')
        text=parts[1] if len(parts)>1 else text
        if text.startswith('json\n'): text=text[5:]
    s=text.find('{'); e=text.rfind('}')
    if s>=0 and e>s:
        try: return json.loads(text[s:e+1])
        except: return None
    return None

for t in TASKS:
    prompt=(ROOT/'prompts'/f'{t}.txt').read_text()
    def ans(alias):
        return (RESP/MODEL_DIR[alias]/f'{t}.txt').read_text()
    content=PROMPT_TMPL.format(prompt=prompt, ans_a=ans(mapping[t]['A']), ans_b=ans(mapping[t]['B']))
    for j_alias, j_model in JUDGES:
        path=OUT/f'{t}-{j_alias}.json'
        raw=call(j_model, content)
        parsed=parse(raw)
        path.write_text(json.dumps(parsed if parsed is not None else {'__raw__':raw}, ensure_ascii=False, indent=2))
        print(t, j_alias, 'ok' if parsed is not None else 'raw')
        time.sleep(2)
