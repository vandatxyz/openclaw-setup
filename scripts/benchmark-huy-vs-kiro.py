#!/usr/bin/env python3
"""
Blind A/B benchmark — Huy Tech opus-4-8 vs Kiro opus-4.8 — judged by Kiro opus-4.7.
Slim version: 4 prompts, capped tokens, designed to fit within Huy Tech 20K/day trial.
Result saved to /tmp/benchmark-result.json + printed to stdout.
"""
import json, sqlite3, urllib.request, urllib.error, time, random, os, sys

DB = "/var/lib/docker/volumes/9router_custom_9router-data/_data/db/data.sqlite"

# --- Endpoints ---
def get_huy_key():
    con = sqlite3.connect(DB)
    row = con.execute(
        "SELECT json_extract(data,'$.apiKey') FROM providerConnections "
        "WHERE provider='anthropic-compatible-9d2ad44c-10f4-4b39-95ab-5cae25174f26' LIMIT 1"
    ).fetchone()
    con.close()
    return row[0] if row else None

def get_router_key():
    cfg = json.load(open("/root/.openclaw/openclaw.json"))
    return cfg["models"]["providers"]["9router"]["apiKey"]

ENDPOINTS = {
    "huy":   {"base": "https://api.huyztech.store/v1/ai", "key": get_huy_key(),    "model": "claude-opus-4-8"},
    "kiro":  {"base": "http://127.0.0.1:20128/v1",        "key": get_router_key(), "model": "kr/claude-opus-4.8"},
    "judge": {"base": "http://127.0.0.1:20128/v1",        "key": get_router_key(), "model": "kr/claude-opus-4.7"},
}

def call(endpoint_id, prompt, max_tokens=600, system=None, retries=3):
    last_err = None
    for attempt in range(retries):
        if attempt > 0:
            time.sleep(8 + attempt * 5)
        ep = ENDPOINTS[endpoint_id]
        body = {"model": ep["model"], "max_tokens": max_tokens, "stream": True,
                "messages": [{"role": "user", "content": prompt}]}
        if system: body["system"] = system
        req = urllib.request.Request(
            ep["base"] + "/messages",
            data=json.dumps(body).encode(),
            headers={
                "x-api-key": ep["key"],
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
                "accept": "text/event-stream",
                "user-agent": "curl/8.5.0",
            },
        )
        text, usage = [], None
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                for raw in r:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"): continue
                    payload = line[5:].strip()
                    if not payload: continue
                    try: ev = json.loads(payload)
                    except: continue
                    t = ev.get("type")
                    if t == "content_block_delta":
                        d = ev.get("delta", {})
                        if d.get("type") == "text_delta":
                            text.append(d.get("text", ""))
                    elif t == "message_delta":
                        usage = ev.get("usage")
            latency = round(time.time() - t0, 2)
        except urllib.error.HTTPError as he:
            body_s = he.read().decode("utf-8", "replace")[:200]
            last_err = f"HTTP {he.code}: {body_s}"
            continue
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
            continue
        out_text = "".join(text)
        if out_text.strip() == "The request could not be completed. Please try again.":
            last_err = "upstream-reject"
            continue
        return {"text": out_text, "usage": usage, "latency": latency, "attempt": attempt + 1}
    return {"error": last_err, "text": "", "latency": 0}

# Slim prompt set — 4 prompts, ~3-4K total token budget per provider
PROMPTS = [
    {"id": "P1_code", "category": "Coding correctness",
     "prompt": "Write a Python function `find_kth_largest(nums, k)` using a min-heap of size k. Include type hints and a 1-line docstring. Reject invalid k with ValueError. Below the function, add one comment line with the time complexity."},
    {"id": "P2_logic", "category": "Logic puzzle",
     "prompt": "Three friends — An, Bình, Châu — sit in a row. An is not in the middle. Bình is to the left of Châu. Châu is not on the left end. Show your reasoning briefly then state the final order from left to right."},
    {"id": "P3_vn", "category": "Vietnamese explanation",
     "prompt": "Viết một đoạn 4 câu bằng tiếng Việt giải thích recursion qua ẩn dụ búp bê Matryoshka. Văn phong tự nhiên, không thuật ngữ tiếng Anh ngoài 'recursion'."},
    {"id": "P4_count", "category": "Edge case counting",
     "prompt": "Count the letter 'i' in this sentence: 'Mississippi is a beautiful state with rivers, hills, and a vivid history.' Show your count and final answer."},
]

random.seed(int(time.time()))

# --- Run providers ---
results = []
for p in PROMPTS:
    print(f"\n>>> {p['id']} - {p['category']}", flush=True)
    out = {"id": p["id"], "category": p["category"], "prompt": p["prompt"]}
    for provider in ("huy", "kiro"):
        print(f"  calling {provider}...", flush=True)
        r = call(provider, p["prompt"], max_tokens=600)
        out[provider] = r
        if r.get("error"):
            print(f"  {provider}: ERR {r['error'][:120]}", flush=True)
        else:
            print(f"  {provider}: {len(r.get('text',''))} chars in {r.get('latency')}s (attempt {r.get('attempt')})", flush=True)
        time.sleep(4)
    coin = random.choice([True, False])
    out["A_is"] = "huy" if coin else "kiro"
    out["B_is"] = "kiro" if coin else "huy"
    out["A_text"] = out[out["A_is"]].get("text", "")
    out["B_text"] = out[out["B_is"]].get("text", "")
    results.append(out)

# --- Judge ---
JUDGE_SYSTEM = """You are an impartial judge evaluating two AI model outputs labeled A and B. You do NOT know which model produced each. Score on:
- correctness (0-10): factual accuracy and instruction-following
- clarity (0-5): prose quality, structure, formatting
Penalize anything that fails the explicit constraints in the prompt.

Reply in STRICT JSON only, no markdown:
{"prompt_id":"...","A":{"correctness":N,"clarity":N,"notes":"..."},"B":{"correctness":N,"clarity":N,"notes":"..."},"winner":"A|B|tie","reason":"<one sentence>"}"""

def judge(item):
    user = (f"Prompt ID: {item['id']}\nCategory: {item['category']}\n\n"
            f"PROMPT:\n{item['prompt']}\n\n"
            f"----- ANSWER A -----\n{item['A_text'] or '[empty]'}\n\n"
            f"----- ANSWER B -----\n{item['B_text'] or '[empty]'}\n\nScore now.")
    r = call("judge", user, max_tokens=800, system=JUDGE_SYSTEM)
    raw = r.get("text", "").strip()
    s = raw.find("{"); e = raw.rfind("}")
    if s >= 0 and e > s:
        try: return json.loads(raw[s:e+1])
        except Exception as ex: return {"error": str(ex), "raw": raw[:400]}
    return {"error": "no json", "raw": raw[:400] or r.get("error", "no output")}

print("\n========= JUDGING =========\n", flush=True)
for item in results:
    print(f">>> judging {item['id']}", flush=True)
    item["judge"] = judge(item)
    print(json.dumps(item["judge"], ensure_ascii=False)[:300], flush=True)
    time.sleep(3)

# --- Tally ---
print("\n========= UNBLINDED RESULTS =========\n")
totals = {"huy": {"correct": 0, "clarity": 0, "wins": 0, "ties": 0},
          "kiro": {"correct": 0, "clarity": 0, "wins": 0, "ties": 0}}
for it in results:
    j = it["judge"]
    if "error" in j or "A" not in j: continue
    a, b = it["A_is"], it["B_is"]
    totals[a]["correct"] += j["A"].get("correctness", 0)
    totals[a]["clarity"] += j["A"].get("clarity", 0)
    totals[b]["correct"] += j["B"].get("correctness", 0)
    totals[b]["clarity"] += j["B"].get("clarity", 0)
    w = j.get("winner")
    if w == "A": totals[a]["wins"] += 1
    elif w == "B": totals[b]["wins"] += 1
    elif w == "tie":
        totals[a]["ties"] += 1; totals[b]["ties"] += 1
    print(f"{it['id']}: A={a}({j['A'].get('correctness','?')}/{j['A'].get('clarity','?')})  "
          f"B={b}({j['B'].get('correctness','?')}/{j['B'].get('clarity','?')})  winner={w}")

n = len([r for r in results if "error" not in r["judge"]])
print(f"\n====== TOTALS over {n} prompts ======")
print(f"{'Provider':<8} {'Correct':<10} {'Clarity':<10} {'Wins':<6} {'Ties':<6}")
for k, v in totals.items():
    print(f"{k:<8} {v['correct']}/{n*10:<8} {v['clarity']}/{n*5:<8} {v['wins']:<6} {v['ties']:<6}")

with open("/tmp/benchmark-result.json", "w") as f:
    json.dump({"results": results, "totals": totals, "n": n,
               "ran_at": time.strftime("%Y-%m-%d %H:%M:%S %z")}, f, ensure_ascii=False, indent=2)
print("\nSaved: /tmp/benchmark-result.json")
