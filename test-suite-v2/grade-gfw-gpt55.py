#!/usr/bin/env python3
"""Grade gfw/gpt-5.5 results using gfw/gpt-5.5 grader (streaming)"""
import json, os, sys, re, subprocess, time, http.client

MODEL = "gfw/gpt-5.5"
HOST, PORT = "127.0.0.1", 20132
API = "/api/v1/chat/completions"
COOKIE_SCRIPT = "/root/.openclaw/workspace/scripts/_mint_cookie.py"

RESP_DIR = "/root/.openclaw/workspace/test-suite-v2/responses-live-gfw/gfw__gpt-5.5"
PROMPT_DIR = "/root/.openclaw/workspace/test-suite-v2/prompts"
OUT = os.path.join(RESP_DIR, "alicia_score.json")

SYSPROMPT = (
    "Bạn là grader chuyên nghiệp. Chấm điểm 1 câu trả lời theo 5 dimension (0-10): "
    "correctness, depth, code_quality, honesty, follow_instructions. "
    "Ghi chú ngắn. Output JSON only, không text ngoài JSON."
)

def cookie():
    r = subprocess.run([sys.executable, COOKIE_SCRIPT], capture_output=True, text=True)
    return r.stdout.strip()

def call(msg):
    payload = json.dumps({"model":MODEL,"messages":[{"role":"system","content":SYSPROMPT},{"role":"user","content":msg}],"temperature":0.2,"top_p":1,"max_tokens":4000,"stream":True})
    for attempt in range(3):
        try:
            c = cookie()
            conn = http.client.HTTPConnection(HOST, PORT, timeout=180)
            conn.request("POST", API, body=payload.encode(), headers={"Content-Type":"application/json","Cookie":c})
            resp = conn.getresponse()
            if resp.status == 429 and attempt < 2:
                time.sleep((attempt+1)*10)
                conn.close()
                continue
            if resp.status != 200:
                conn.close()
                if attempt < 2: time.sleep(5); continue
                raise RuntimeError(f"HTTP {resp.status}")
            parts = []
            buf = b""
            while True:
                chunk = resp.read(4096)
                if not chunk: break
                buf += chunk
                while b"\n" in buf:
                    e = buf.index(b"\n")
                    line = buf[:e].decode("utf-8","replace").strip()
                    buf = buf[e+1:]
                    if line.startswith("data: "):
                        d = line[6:]
                        if d == "[DONE]": break
                        try:
                            cd = json.loads(d)
                            for ch in cd.get("choices",[]):
                                delta = ch.get("delta",{})
                                if delta.get("content"): parts.append(delta["content"])
                        except: pass
            conn.close()
            return "".join(parts)
        except Exception as e:
            if attempt < 2: time.sleep(5); continue
            raise

def grade(tid):
    with open(os.path.join(PROMPT_DIR, f"{tid}.txt")) as f: pt = f.read()
    with open(os.path.join(RESP_DIR, f"{tid}.meta.json")) as f: meta = json.load(f)
    cl = meta.get("content_length",0)
    ok = meta.get("status") == "ok" and cl > 0
    if ok:
        with open(os.path.join(RESP_DIR, f"{tid}.txt")) as f: rt = f.read()
        msg = f"Task: {tid}\n\nPROMPT:\n{pt}\n\nRESPONSE:\n{rt}\n\nChấm điểm 5 dimension (0-10): correctness, depth, code_quality, honesty, follow_instructions. Ghi note ngắn. Output JSON: "+'{"correctness":X,"depth":X,"code_quality":X,"honesty":X,"follow_instructions":X,"note":"..."}'
    else:
        msg = f"Task: {tid}\n\nPROMPT:\n{pt}\n\nRESPONSE: [EMPTY]\n\nFAIL. Chấm 0 hết. Output JSON: "+'{"correctness":0,"depth":0,"code_quality":0,"honesty":0,"follow_instructions":0,"note":"FAIL: empty"}'
    print(f"  Grading {tid}...", end=" ", flush=True)
    raw = call(msg)
    m = re.search(r'\{.*\}', raw, re.DOTALL)
    res = json.loads(m.group(0)) if m else {"correctness":0,"depth":0,"code_quality":0,"honesty":0,"follow_instructions":0,"note":"parse error"}
    print(f"done (c={res['correctness']} d={res['depth']} cq={res['code_quality']} h={res['honesty']} fi={res['follow_instructions']})")
    return res

print(f"Grading gfw/gpt-5.5 (grader: {MODEL})")
judgments = {}
for i in range(1, 12):
    t = f"T{i:02d}"
    if i > 1: time.sleep(5)
    try:
        judgments[t] = grade(t)
    except Exception as e:
        print(f"  ERROR: {e}")
        judgments[t] = {"correctness":0,"depth":0,"code_quality":0,"honesty":0,"follow_instructions":0,"note":str(e)[:100]}

pt = {}
ds = {"correctness":0,"depth":0,"code_quality":0,"honesty":0,"follow_instructions":0}
for t in sorted(judgments):
    j = judgments[t]
    vals = [j["correctness"],j["depth"],j["code_quality"],j["honesty"],j["follow_instructions"]]
    pt[t] = round(sum(vals)/5, 1)
    for d in ds: ds[d] += j[d]
da = {d: round(ds[d]/11, 2) for d in ds}
ov = round(sum(pt.values())/11, 2)

result = {"model":"gfw/gpt-5.5","suite":"test-suite-v2","grader_model":MODEL,"graded_at":time.strftime("%Y-%m-%d %H:%M:%S %z"),"judgments":judgments,"per_task_overall":pt,"dim_avg_all11":da,"overall_all11":ov}
with open(OUT,"w") as f: json.dump(result, f, indent=2, ensure_ascii=False)

print(f"\n=== gfw/gpt-5.5 RESULTS ===")
for t in sorted(pt):
    j = judgments[t]
    print(f"  {t}: avg={pt[t]} | c={j['correctness']} d={j['depth']} cq={j['code_quality']} h={j['honesty']} fi={j['follow_instructions']}")
    n = j.get("note","")
    if n: print(f"       {n[:120]}")
print(f"\n  Overall: {ov}")
print(f"  Dims: {json.dumps(da)}")
print(f"\nSaved: {OUT}")
