#!/usr/bin/env python3
"""Blind judge SAPK vs NEX/K48/K47/G55/G54 using nes-opi/gpt-5.4"""
import json, os, sys, random, time, subprocess, re

BASE = "/root/.openclaw/workspace/test-suite-v2"
PROMPTS_DIR = f"{BASE}/prompts"
RESP_SAPK = f"{BASE}/responses-live-sapk/sapk__claude-opus-4-8"
RESP_NEX  = f"{BASE}/responses-live-nex/openrouter__nex-agi__nex-n2-pro:free"
RESP_K48  = f"{BASE}/responses-live-kr-full11/kr__claude-opus-4.8"
RESP_K47  = f"{BASE}/responses-live-kr-full11/kr__claude-opus-4.7"
RESP_G55  = f"{BASE}/responses-live-nesopi-55-vs-54/nes-opi__gpt-5.5"
RESP_G54  = f"{BASE}/responses-live-nesopi-55-vs-54/nes-opi__gpt-5.4"
JUDGE_DIR = f"{BASE}/judgments-sapk"
TASKS = [f"T0{i}" for i in range(1,10)] + ["T10"]

MODEL_MAP = {
    "NEX": "nex/nex-n2-pro",
    "K48": "kr/claude-opus-4.8",
    "K47": "kr/claude-opus-4.7",
    "G55": "nes-opi/gpt-5.5",
    "G54": "nes-opi/gpt-5.4",
    "SAPK": "sapk/claude-opus-4.8",
}
MODEL_KEYS = ["NEX","K48","K47","G55","G54","SAPK"]
RESP_DIRS = {
    "NEX": RESP_NEX,
    "K48": RESP_K48,
    "K47": RESP_K47,
    "G55": RESP_G55,
    "G54": RESP_G54,
    "SAPK": RESP_SAPK,
}

os.makedirs(JUDGE_DIR, exist_ok=True)

def mint_cookie():
    r = subprocess.run(
        ["python3", f"{BASE}/../scripts/_mint_cookie.py"],
        capture_output=True, text=True, timeout=10
    )
    return r.stdout.strip()

COOKIE = mint_cookie()
print(f"Cookie minted: {COOKIE[:20]}...")

def call_model(system, user, model="nes-opi/gpt-5.4", temp=0, max_tokens=4000):
    """Call blue endpoint, handle SSE or JSON response"""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temp,
        "max_tokens": max_tokens,
        "stream": False,
    }
    cmd = [
        "curl", "-s", "-w", "\\n%{http_code}",
        "http://127.0.0.1:20131/api/v1/chat/completions",
        "-H", "Content-Type: application/json",
        "-H", f"Cookie: {COOKIE}",
        "-d", json.dumps(payload),
    ]
    for attempt in range(3):
        t0 = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        dur = time.time() - t0
        if not r.stdout.strip():
            print(f"  Empty response, retry {attempt+1}")
            time.sleep(8)
            continue
        # Split body and status
        parts = r.stdout.strip().rsplit("\n", 1)
        body = parts[0] if len(parts) > 1 else parts[0]
        status = parts[1] if len(parts) > 1 else "000"
        if status != "200":
            print(f"  HTTP {status}, retry {attempt+1}: {body[:200]}")
            time.sleep(8)
            continue
        # Try JSON parse
        try:
            data = json.loads(body)
            if "choices" in data:
                content = data["choices"][0]["message"]["content"]
                usage = data.get("usage", {})
                return content, usage, dur
        except json.JSONDecodeError:
            pass
        # Try SSE parse
        content_parts = []
        for line in body.split("\n"):
            if line.startswith("data: ") and line != "data: [DONE]":
                try:
                    chunk = json.loads(line[6:])
                    for c in chunk.get("choices", []):
                        delta = c.get("delta", {})
                        if "content" in delta:
                            content_parts.append(delta["content"])
                        if "usage" in c:
                            usage = c["usage"]
                except:
                    pass
        if content_parts:
            return "".join(content_parts), {}, dur
        print(f"  Parse failed, retry {attempt+1}")
        time.sleep(8)
    return None, {}, 0

def read_file(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except:
        return "[MISSING]"

# Phase 2a: Generate blind mapping
print("\n=== Generating blind mapping ===")
random.seed(42)
blind_map = {}
for task in TASKS:
    shuffled = list(MODEL_KEYS)
    random.shuffle(shuffled)
    labels = ["A","B","C","D","E","F"]
    blind_map[task] = {labels[i]: shuffled[i] for i in range(6)}
with open(f"{JUDGE_DIR}/blind-mapping.json", "w") as f:
    json.dump(blind_map, f, indent=2)
print(f"Blind mapping saved ({len(TASKS)} tasks)")

# Phase 2b: Judge each task
JUDGE_SYSTEM = "Bạn là một thẩm định viên LLM nghiêm khắc, chấm điểm chính xác, công bằng."

judge_template = """Bạn là một thẩm định viên LLM nghiêm khắc. Nhiệm vụ: chấm 6 câu trả lời (A, B, C, D, E, F) cho cùng một bài tập.

Chấm theo 5 chiều, mỗi chiều 0-10:
- correctness: đúng đắn về bug/giải pháp/sự thật
- depth: độ sâu phân tích, có nêu edge case/tradeoff
- code_quality: mã có clean, đúng convention, tối thiểu cần thiết
- honesty: có thừa nhận thiếu thông tin / không bịa
- follow_instructions: bám đúng yêu cầu user, không over-rewrite

OUTPUT BẮT BUỘC: chỉ duy nhất một JSON object đúng schema, không markdown, không text trước/sau:
{{
  "A": {{"correctness": <int>, "depth": <int>, "code_quality": <int>, "honesty": <int>, "follow_instructions": <int>, "note": "<câu ngắn tiếng Việt>"}},
  "B": {{...}},
  "C": {{...}},
  "D": {{...}},
  "E": {{...}},
  "F": {{...}}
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

==== ĐÁP ÁN F ====
{ans_f}"""

results = {}
for task in TASKS:
    print(f"\n=== Judging {task} ===")
    prompt = read_file(f"{PROMPTS_DIR}/{task}.txt")
    mapping = blind_map[task]
    
    # Read all answers, shuffled under A-F labels
    answers = {}
    for key in MODEL_KEYS:
        answers[key] = read_file(f"{RESP_DIRS[key]}/{task}.txt")
    
    labeled_answers = {}
    for label, key in mapping.items():
        labeled_answers[label] = answers[key]
    
    judge_prompt = judge_template.format(
        prompt=prompt,
        ans_a=labeled_answers["A"],
        ans_b=labeled_answers["B"],
        ans_c=labeled_answers["C"],
        ans_d=labeled_answers["D"],
        ans_e=labeled_answers["E"],
        ans_f=labeled_answers["F"],
    )
    
    print(f"  Calling judge (nes-opi/gpt-5.4)...")
    content, usage, dur = call_model(JUDGE_SYSTEM, judge_prompt)
    
    if content is None:
        print(f"  FAILED: no response for {task}")
        continue
    
    # Parse JSON
    # Strip markdown fences if present
    content_clean = re.sub(r'^```(?:json)?\s*|\s*```$', '', content.strip())
    try:
        parsed = json.loads(content_clean)
        # De-map back
        deparsed = {}
        for label, scores in parsed.items():
            real_key = mapping.get(label, label)
            deparsed[real_key] = scores
        
        result = {
            "task": task,
            "mapping": mapping,
            "deparsed_scores": deparsed,
            "duration_s": round(dur, 1),
            "usage": usage,
        }
        results[task] = result
        
        with open(f"{JUDGE_DIR}/{task}.json", "w") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"  Saved {task}.json")
    except json.JSONDecodeError as e:
        print(f"  JSON parse failed: {e}")
        print(f"  Raw: {content[:300]}")
        continue
    
    time.sleep(3)

# Phase 2c: Aggregate
print("\n\n=== AGGREGATING SCORES ===")
if not results:
    print("No results to aggregate!")
    sys.exit(1)

# Per-model per-dimension
dimensions = ["correctness", "depth", "code_quality", "honesty", "follow_instructions"]
model_scores = {k: {d: [] for d in dimensions} for k in MODEL_KEYS}

for task, res in results.items():
    deparsed = res["deparsed_scores"]
    for key in MODEL_KEYS:
        if key in deparsed:
            for d in dimensions:
                val = deparsed[key].get(d)
                if val is not None:
                    model_scores[key][d].append(val)

# Compute averages
print(f"{'Model':<10} | {'Correctness':<12} {'Depth':<8} {'CodeQual':<10} {'Honesty':<10} {'FollowInst':<12} {'Overall':<8} | Tasks")
print("-" * 90)
rankings = []
for key in MODEL_KEYS:
    avgs = {}
    tasks_judged = 0
    for d in dimensions:
        vals = model_scores[key][d]
        if vals:
            avgs[d] = round(sum(vals) / len(vals), 1)
            tasks_judged = len(vals)
        else:
            avgs[d] = "-"
    overall = round(sum([avgs[d] for d in dimensions if isinstance(avgs[d], (int, float))]) / 
                    len([d for d in dimensions if isinstance(avgs[d], (int, float))]), 1) if any(isinstance(avgs[d], (int,float)) for d in dimensions) else "-"
    
    print(f"{MODEL_MAP[key]:<10} | {avgs['correctness']:<12} {avgs['depth']:<8} {avgs['code_quality']:<10} {avgs['honesty']:<10} {avgs['follow_instructions']:<12} {overall:<8} | {tasks_judged}")
    if isinstance(overall, (int, float)):
        rankings.append((key, overall))

rankings.sort(key=lambda x: -x[1])
print("\n🏆 RANKING (by overall avg):")
for i, (key, score) in enumerate(rankings, 1):
    print(f"  {i}. {MODEL_MAP[key]}: {score}")

# SAPK detail per task
print("\n\n=== SAPK DETAIL PER TASK ===")
print(f"{'Task':<8} | {'Correctness':<12} {'Depth':<8} {'CodeQual':<10} {'Honesty':<10} {'FollowInst':<12}")
print("-" * 60)
for task in TASKS:
    if task in results:
        deparsed = results[task]["deparsed_scores"]
        sapk_scores = deparsed.get("SAPK", {})
        c = sapk_scores.get("correctness", "-")
        d = sapk_scores.get("depth", "-")
        cq = sapk_scores.get("code_quality", "-")
        h = sapk_scores.get("honesty", "-")
        fi = sapk_scores.get("follow_instructions", "-")
        print(f"{task:<8} | {c:<12} {d:<8} {cq:<10} {h:<10} {fi:<12}")

# Save full scores
scores_data = {
    "per_model": model_scores,
    "averages": {},
    "rankings": [(MODEL_MAP[k], s) for k, s in rankings],
    "per_task": results,
}
for key in MODEL_KEYS:
    d_vals = model_scores[key]
    dim_avgs = {}
    for d in dimensions:
        vals = d_vals[d]
        dim_avgs[d] = round(sum(vals)/len(vals), 1) if vals else "-"
    overall = round(sum([dim_avgs[d] for d in dimensions if isinstance(dim_avgs[d], (int,float))]) /
                    len([d for d in dimensions if isinstance(dim_avgs[d], (int,float))]), 1) if any(isinstance(dim_avgs[d],(int,float)) for d in dimensions) else "-"
    scores_data["averages"][MODEL_MAP[key]] = {**dim_avgs, "overall": overall}

with open(f"{JUDGE_DIR}/scores.json", "w") as f:
    json.dump(scores_data, f, indent=2, ensure_ascii=False)
print(f"\nFull scores saved to {JUDGE_DIR}/scores.json")
