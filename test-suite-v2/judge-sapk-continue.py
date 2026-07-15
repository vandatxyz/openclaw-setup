#!/usr/bin/env python3
"""Continue blind judge for SAPK: judge missing tasks using Python urllib + SSE handling"""
import json, os, sys, random, time, subprocess, re, urllib.request

BASE = "/root/.openclaw/workspace/test-suite-v2"
PROMPTS_DIR = f"{BASE}/prompts"
JUDGE_DIR = f"{BASE}/judgments-sapk"
TASKS = [f"T0{i}" for i in range(1,10)] + ["T10"]

MODEL_KEYS = ["NEX","K48","K47","G55","G54","SAPK"]
RESP_DIRS = {
    "NEX":  f"{BASE}/responses-live-nex/openrouter__nex-agi__nex-n2-pro:free",
    "K48":  f"{BASE}/responses-live-kr-full11/kr__claude-opus-4.8",
    "K47":  f"{BASE}/responses-live-kr-full11/kr__claude-opus-4.7",
    "G55":  f"{BASE}/responses-live-nesopi-55-vs-54/nes-opi__gpt-5.5",
    "G54":  f"{BASE}/responses-live-nesopi-55-vs-54/nes-opi__gpt-5.4",
    "SAPK": f"{BASE}/responses-live-sapk/sapk__claude-opus-4-8",
}
MODEL_MAP = {
    "NEX": "nex/nex-n2-pro",
    "K48": "kr/claude-opus-4.8",
    "K47": "kr/claude-opus-4.7",
    "G55": "nes-opi/gpt-5.5",
    "G54": "nes-opi/gpt-5.4",
    "SAPK": "sapk/claude-opus-4.8",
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

def parse_sse(body):
    """Parse SSE stream body into full content text"""
    content_parts = []
    for line in body.split("\n"):
        if line.startswith("data: ") and line.strip() != "data: [DONE]":
            try:
                chunk = json.loads(line[6:])
                for c in chunk.get("choices", []):
                    delta = c.get("delta", {})
                    if "content" in delta:
                        content_parts.append(delta["content"])
            except json.JSONDecodeError:
                pass
    return "".join(content_parts)

def call_model_urllib(system, user, model="nes-opi/gpt-5.4", temp=0, max_tokens=4000):
    """Call blue endpoint using urllib, always stream=True, parse SSE"""
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temp,
        "max_tokens": max_tokens,
        "stream": True,
    })
    
    for attempt in range(3):
        t0 = time.time()
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:20131/api/v1/chat/completions",
                data=payload.encode(),
                headers={"Content-Type": "application/json", "Cookie": COOKIE},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=300) as resp:
                body = resp.read().decode()
            dur = time.time() - t0
            
            content = parse_sse(body)
            if content:
                return content, {}, dur
            
            # Check for error JSON
            try:
                err_data = json.loads(body)
                if "error" in err_data:
                    print(f"  API error (attempt {attempt+1}): {err_data['error']['message'][:200]}")
                    time.sleep(8)
                    continue
            except json.JSONDecodeError:
                pass
            
            print(f"  Empty content (attempt {attempt+1}), retrying...")
            time.sleep(8)
            
        except urllib.error.HTTPError as e:
            dur = time.time() - t0
            err_body = e.read().decode()
            print(f"  HTTP {e.code} (attempt {attempt+1}): {err_body[:200]}")
            time.sleep(8)
            continue
        except Exception as e:
            dur = time.time() - t0
            print(f"  Exception (attempt {attempt+1}): {e}")
            time.sleep(8)
            continue
    
    return None, {}, 0

def read_file(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except:
        return "[MISSING]"

# Load existing blind mapping
with open(f"{JUDGE_DIR}/blind-mapping.json") as f:
    blind_map = json.load(f)

# Determine missing tasks
missing_tasks = []
for task in TASKS:
    if os.path.exists(f"{JUDGE_DIR}/{task}.json"):
        print(f"  {task} already judged, skipping")
    else:
        missing_tasks.append(task)

if not missing_tasks:
    print("All tasks already judged! Proceeding to aggregation.")
else:
    print(f"\nMissing {len(missing_tasks)} tasks: {missing_tasks}")
    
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

    for task in missing_tasks:
        print(f"\n=== Judging {task} ===")
        prompt = read_file(f"{PROMPTS_DIR}/{task}.txt")
        mapping = blind_map[task]
        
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
        
        print(f"  Calling judge (nes-opi/gpt-5.4, stream)...")
        content, usage, dur = call_model_urllib(JUDGE_SYSTEM, judge_prompt)
        
        if content is None:
            print(f"  FAILED: no response for {task}")
            continue
        
        # Parse JSON from content
        content_clean = re.sub(r'^```(?:json)?\s*|\s*```$', '', content.strip())
        try:
            parsed = json.loads(content_clean)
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
            
            with open(f"{JUDGE_DIR}/{task}.json", "w") as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
            print(f"  Saved {task}.json")
        except json.JSONDecodeError as e:
            print(f"  JSON parse failed: {e}")
            print(f"  Raw: {content[:500]}")
            continue
        
        time.sleep(2)

# === AGGREGATE ALL ===
print("\n\n=== AGGREGATING ALL SCORES ===")
dimensions = ["correctness", "depth", "code_quality", "honesty", "follow_instructions"]
model_scores = {k: {d: [] for d in dimensions} for k in MODEL_KEYS}
results = {}

for task in TASKS:
    p = f"{JUDGE_DIR}/{task}.json"
    if not os.path.exists(p):
        print(f"  WARNING: {task}.json not found, skipping")
        continue
    with open(p) as f:
        res = json.load(f)
    results[task] = res
    deparsed = res["deparsed_scores"]
    for key in MODEL_KEYS:
        if key in deparsed:
            for d in dimensions:
                val = deparsed[key].get(d)
                if val is not None:
                    model_scores[key][d].append(val)

print(f"{'Model':<30} | {'Correctness':<12} {'Depth':<8} {'CodeQual':<10} {'Honesty':<10} {'FollowInst':<12} {'Overall':<8} | Tasks")
print("-" * 105)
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
    valid_vals = [avgs[d] for d in dimensions if isinstance(avgs[d], (int, float))]
    overall = round(sum(valid_vals) / len(valid_vals), 1) if valid_vals else "-"
    
    print(f"{MODEL_MAP[key]:<30} | {avgs['correctness']:<12} {avgs['depth']:<8} {avgs['code_quality']:<10} {avgs['honesty']:<10} {avgs['follow_instructions']:<12} {overall:<8} | {tasks_judged}")
    if isinstance(overall, (int, float)):
        rankings.append((key, overall))

rankings.sort(key=lambda x: -x[1])
print("\n🏆 RANKING (by overall avg):")
for i, (key, score) in enumerate(rankings, 1):
    print(f"  {i}. {MODEL_MAP[key]}: {score}")

# Per-task detail for SAPK
print(f"\n\n=== SAPK DETAIL PER TASK ===")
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
    valid = [dim_avgs[d] for d in dimensions if isinstance(dim_avgs[d], (int,float))]
    overall = round(sum(valid)/len(valid), 1) if valid else "-"
    scores_data["averages"][MODEL_MAP[key]] = {**dim_avgs, "overall": overall}

with open(f"{JUDGE_DIR}/scores.json", "w") as f:
    json.dump(scores_data, f, indent=2, ensure_ascii=False)
print(f"\n✅ Full scores saved to {JUDGE_DIR}/scores.json")
