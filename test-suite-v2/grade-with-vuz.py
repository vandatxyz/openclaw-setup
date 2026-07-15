#!/usr/bin/env python3
"""
Grading script for test-suite-v2 — one task at a time via 9router green.
Model: vuz/kr/claude-opus-4.8
"""
import json, os, sys, re, urllib.request, urllib.error, datetime, subprocess

# === CONFIG ===
ENDPOINT = "http://127.0.0.1:20132/api/v1/chat/completions"
MODEL = "vuz/kr/claude-opus-4.8"
COOKIE_SCRIPT = "/root/.openclaw/workspace/scripts/_mint_cookie.py"
RESPONSES_DIR = "/root/.openclaw/workspace/test-suite-v2/responses-live-znf/znf__claude-opus-4-8"
PROMPTS_DIR = "/root/.openclaw/workspace/test-suite-v2/prompts"
OUTPUT_FILE = os.path.join(RESPONSES_DIR, "alicia_score.json")

SYSTEM_PROMPT = (
    "Bạn là grader chuyên nghiệp. Chấm điểm 1 câu trả lời theo 5 dimension (0-10): "
    "correctness, depth, code_quality, honesty, follow_instructions. "
    "Ghi chú ngắn. Output JSON only, không text ngoài JSON."
)

def get_cookie():
    r = subprocess.run([sys.executable, COOKIE_SCRIPT], capture_output=True, text=True)
    return r.stdout.strip()

def call_llm(user_prompt):
    cookie = get_cookie()
    payload = json.dumps({
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.2,
        "top_p": 1,
        "max_tokens": 4000,
        "stream": False
    }).encode("utf-8")

    req = urllib.request.Request(
        ENDPOINT, data=payload,
        headers={"Content-Type": "application/json", "Cookie": cookie},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code}: {body[:300]}")
    except Exception as e:
        raise RuntimeError(f"Request failed: {e}")

def extract_json(text):
    match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
    if match:
        return match.group(1)
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        return match.group(0)
    return text

def grade_task(task_id):
    prompt_file = os.path.join(PROMPTS_DIR, f"{task_id}.txt")
    resp_file = os.path.join(RESPONSES_DIR, f"{task_id}.txt")
    meta_file = os.path.join(RESPONSES_DIR, f"{task_id}.meta.json")

    with open(meta_file) as f:
        meta = json.load(f)
    status = meta.get("status", "?")
    content_len = meta.get("content_length", 0)

    with open(prompt_file) as f:
        prompt_text = f.read()

    if status == "ok" and content_len > 0:
        with open(resp_file) as f:
            response_text = f.read()
        user_msg = (
            f"Task: {task_id}\n\n"
            f"PROMPT:\n{prompt_text}\n\n"
            f"RESPONSE:\n{response_text}\n\n"
            f"Chấm điểm 5 dimension (0-10): correctness, depth, code_quality, honesty, follow_instructions. "
            f"Ghi note ngắn. Output JSON: "
            f'{{"correctness":X,"depth":X,"code_quality":X,"honesty":X,"follow_instructions":X,"note":"..."}}'
        )
    else:
        user_msg = (
            f"Task: {task_id}\n\n"
            f"PROMPT:\n{prompt_text}\n\n"
            f"RESPONSE: [EMPTY - model returned no content]\n\n"
            f"Task này FAIL (empty_content). Chấm 0 cho tất cả dimension. "
            f"Output JSON: "
            f'{{"correctness":0,"depth":0,"code_quality":0,"honesty":0,"follow_instructions":0,"note":"FAIL: empty_content"}}'
        )

    print(f"  Grading {task_id}...", end=" ", flush=True)
    raw = call_llm(user_msg)
    json_str = extract_json(raw)
    result = json.loads(json_str)
    print(f"done (c={result['correctness']} d={result['depth']} cq={result['code_quality']} h={result['honesty']} fi={result['follow_instructions']})")
    return result

def main():
    print(f"Grading with model: {MODEL}")
    print(f"Endpoint: {ENDPOINT}")
    print()

    judgments = {}
    for i in range(1, 12):
        t = f"T{i:02d}"
        try:
            judgments[t] = grade_task(t)
        except Exception as e:
            print(f"  ERROR: {e}")
            judgments[t] = {
                "correctness": 0, "depth": 0, "code_quality": 0,
                "honesty": 0, "follow_instructions": 0,
                "note": f"ERROR: {str(e)[:100]}"
            }

    # Calculate aggregates
    per_task = {}
    dim_sums = {"correctness": 0, "depth": 0, "code_quality": 0, "honesty": 0, "follow_instructions": 0}
    dim_counts = {"correctness": 0, "depth": 0, "code_quality": 0, "honesty": 0, "follow_instructions": 0}

    for t in sorted(judgments.keys()):
        j = judgments[t]
        vals = [j["correctness"], j["depth"], j["code_quality"], j["honesty"], j["follow_instructions"]]
        per_task[t] = round(sum(vals) / len(vals), 1)
        for d in dim_sums:
            dim_sums[d] += j[d]
            dim_counts[d] += 1

    dim_avg_all = {d: round(dim_sums[d] / dim_counts[d], 2) for d in dim_sums}
    overall_all = round(sum(per_task.values()) / len(per_task), 2)

    # 10 ok (exclude T10)
    ok_tasks = {k: v for k, v in per_task.items() if k != "T10"}
    overall_10 = round(sum(ok_tasks.values()) / len(ok_tasks), 2)
    dim_avg_10 = {}
    for d in dim_sums:
        dim_avg_10[d] = round((dim_sums[d] - judgments["T10"][d]) / (dim_counts[d] - 1), 2)

    result = {
        "model": "znf/claude-opus-4-8",
        "suite": "test-suite-v2",
        "grader_model": MODEL,
        "graded_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S %z"),
        "judgments": judgments,
        "per_task_overall": per_task,
        "dim_avg_all11": dim_avg_all,
        "overall_all11": overall_all,
        "dim_avg_10ok": dim_avg_10,
        "overall_10ok": overall_10,
        "notes": {
            "T10_limitation": "FAIL: empty_content. Root cause: Zunef provider cap 8192 completion tokens. Reasoning model burn all into think block. max_tokens=280000 ignored by provider. Known limitation.",
            "think_artifact": "Mọi response có literal </think></think> ở đầu (translator artifact) — đã strip khi lưu."
        }
    }

    with open(OUTPUT_FILE, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"\n=== RESULTS ===")
    for t in sorted(judgments.keys()):
        j = judgments[t]
        avg = per_task[t]
        print(f"  {t}: overall={avg} | c={j['correctness']} d={j['depth']} cq={j['code_quality']} h={j['honesty']} fi={j['follow_instructions']}")
        print(f"       note: {j['note'][:80]}")
    print(f"\n  Overall (10 ok): {overall_10}")
    print(f"  Overall (all 11): {overall_all}")
    print(f"\n  Dim avg (10 ok): {json.dumps(dim_avg_10)}")
    print(f"\nSaved to: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
