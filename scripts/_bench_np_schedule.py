#!/usr/bin/env python3
"""Single-prompt NP-hard schedule bench across 3 models. Output to /tmp/bench-np-schedule.json."""
import sys, json, urllib.request, time, concurrent.futures

COOKIE = sys.argv[1]
MODELS = sys.argv[2].split(",")

PROMPT = (
    "You are given 8 independent jobs with processing times "
    "p = [8, 7, 6, 5, 4, 4, 3, 2] (job indices 1..8 in this order). "
    "You have 3 identical parallel machines (M1, M2, M3). Each machine processes its "
    "assigned jobs sequentially; the load of a machine is the sum of its jobs' times. "
    "The makespan is max(load over machines). "
    "Find an assignment of every job to exactly one machine that MINIMIZES the makespan. "
    "\n\nReply in EXACTLY this format, no prose, no markdown fences:\n"
    "MAKESPAN = <integer>\n"
    "M1 = [j_a, j_b, ...]\n"
    "M2 = [j_c, j_d, ...]\n"
    "M3 = [j_e, j_f, ...]\n"
    "PROOF = <one short sentence giving a lower-bound argument that makespan cannot be smaller>"
)

def call_model(model: str):
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Be precise. Follow the requested output format exactly."},
            {"role": "user", "content": PROMPT},
        ],
        "temperature": 0,
        "max_tokens": 1200,
        "stream": False,
    }
    req = urllib.request.Request(
        "http://127.0.0.1:20132/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Cookie": COOKIE, "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            obj = json.loads(r.read().decode("utf-8", "replace"))
            text = ""
            for ch in obj.get("choices", []):
                text += (ch.get("message", {}) or {}).get("content") or ""
            usage = obj.get("usage", {}) or {}
            details = usage.get("completion_tokens_details") or {}
            return {
                "model": model,
                "ok": True,
                "model_field": obj.get("model"),
                "text": text.strip(),
                "completion_tokens": usage.get("completion_tokens"),
                "reasoning_tokens": details.get("reasoning_tokens", 0),
                "usage_raw": usage,
                "elapsed_s": round(time.time() - t0, 2),
            }
    except Exception as e:
        return {"model": model, "ok": False, "err": f"{type(e).__name__}: {str(e)[:300]}", "elapsed_s": round(time.time() - t0, 2)}

results = []
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
    futs = {ex.submit(call_model, m): m for m in MODELS}
    for f in concurrent.futures.as_completed(futs):
        results.append(f.result())

results.sort(key=lambda r: MODELS.index(r["model"]))
for r in results:
    print("=" * 80)
    if not r["ok"]:
        print(f"[{r['model']}] ERR {r['err']} (elapsed={r['elapsed_s']}s)")
        continue
    print(f"[{r['model']}] elapsed={r['elapsed_s']}s comp_tok={r['completion_tokens']} reason_tok={r['reasoning_tokens']} model_field={r['model_field']}")
    print("usage_raw:", json.dumps(r["usage_raw"], ensure_ascii=False))
    print("-" * 80)
    print(r["text"])

with open("/tmp/bench-np-schedule.json", "w", encoding="utf-8") as f:
    json.dump({"prompt": PROMPT, "results": results}, f, ensure_ascii=False, indent=2)
print("\nRaw saved: /tmp/bench-np-schedule.json")
