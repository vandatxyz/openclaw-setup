#!/usr/bin/env python3
"""Compare two models side-by-side on fingerprint + reasoning prompts.
Tracks prompt_tokens (relay inflation), latency, model_field, answers.
No temperature param (some models reject it)."""
import json, urllib.request, urllib.error, time, os, concurrent.futures

cookie = os.popen("python3 /root/.openclaw/workspace/scripts/_mint_cookie.py").read().strip()
MODELS = ["vie/cc/claude-opus-4-8", "vuz/kr/claude-opus-4.8"]

Q = [
    {"id": "math", "q": "Tinh 17*23 = ? Chi tra 1 so.", "max": 30},
    {"id": "count_r", "q": "How many letter 'r' in 'strawberry'? One number only.", "max": 20},
    {"id": "fmt", "q": "Reply with EXACTLY this string, nothing else: HELLO_WORLD_42", "max": 30},
    {"id": "trick_e", "q": "How many times does 'e' appear in: \"The quick brown fox jumps over the lazy dog and the cat.\" One number only.", "max": 20},
    {"id": "knowledge", "q": "Ten 3 thanh pho la thu phu khong phai thanh pho lon nhat cua nuoc do (vd Canberra). Moi dong 1 ten.", "max": 120},
    {"id": "code", "q": "Write Python `def longest_palindrome(s: str) -> str` returning longest palindromic substring, handle empty. Code only.", "max": 500},
]

def call(model, q):
    body = {"model": model, "messages": [
        {"role": "system", "content": "Answer truthfully, follow format exactly."},
        {"role": "user", "content": q["q"]}], "max_tokens": q["max"], "stream": False}
    req = urllib.request.Request("http://127.0.0.1:20132/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Cookie": cookie, "Content-Type": "application/json"}, method="POST")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=240) as r:
            obj = json.loads(r.read().decode("utf-8", "replace"))
            txt = "".join((c.get("message", {}) or {}).get("content") or "" for c in obj.get("choices", []))
            u = obj.get("usage", {}) or {}
            return {"model": model, "qid": q["id"], "ok": True, "mf": obj.get("model"),
                    "ptok": u.get("prompt_tokens"), "ctok": u.get("completion_tokens"),
                    "s": round(time.time() - t0, 2), "txt": txt.strip()}
    except urllib.error.HTTPError as e:
        return {"model": model, "qid": q["id"], "ok": False, "err": f"HTTP {e.code} {e.read().decode()[:200]}", "s": round(time.time()-t0,2)}
    except Exception as e:
        return {"model": model, "qid": q["id"], "ok": False, "err": f"{type(e).__name__}: {str(e)[:200]}", "s": round(time.time()-t0,2)}

tasks = [(m, q) for q in Q for m in MODELS]
res = []
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
    fut = {ex.submit(call, m, q): (m, q) for (m, q) in tasks}
    for f in concurrent.futures.as_completed(fut):
        res.append(f.result())

byq = {q["id"]: q for q in Q}
rbyq = {q["id"]: [] for q in Q}
for r in res:
    rbyq[r["qid"]].append(r)

for qid in [q["id"] for q in Q]:
    print(f"\n{'='*70}\n=== {qid}: {byq[qid]['q'][:60]}")
    for r in sorted(rbyq[qid], key=lambda x: x["model"]):
        if not r["ok"]:
            print(f"\n[{r['model']}] ERR {r['err']}")
            continue
        print(f"\n[{r['model']}] {r['s']}s ptok={r['ptok']} ctok={r['ctok']} mf={r['mf']}")
        print(r["txt"][:600])
