#!/usr/bin/env python3
"""
Complete blind judge pipeline for CIP vs 5 models.
"""
import json, os, subprocess, time, re, sys

# Ensure stdout/stderr are unbuffered for real-time logging
sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

BASE = "/root/.openclaw/workspace/test-suite-v2"
OUT_DIR = f"{BASE}/judgments-cipher"

MODEL_DIRS = {
    "NEX": f"{BASE}/responses-live-nex/openrouter__nex-agi__nex-n2-pro:free",
    "K48": f"{BASE}/responses-live-kr-full11/kr__claude-opus-4.8",
    "K47": f"{BASE}/responses-live-kr-full11/kr__claude-opus-4.7",
    "G55": f"{BASE}/responses-live-nesopi-55-vs-54/nes-opi__gpt-5.5",
    "G54": f"{BASE}/responses-live-nesopi-55-vs-54/nes-opi__gpt-5.4",
    "CIP": f"{BASE}/responses-live-cipher/atms__cipher",
}

JUDGE_MODEL = "cmc/deepseek/deepseek-v4-pro"
API_URL = "http://127.0.0.1:20132/api/v1/chat/completions"
LABELS = ["A", "B", "C", "D", "E", "F"]

def mint_cookie():
    result = subprocess.run(
        ["python3", "/root/.openclaw/workspace/scripts/_mint_cookie.py"],
        capture_output=True, text=True
    )
    return result.stdout.strip()

def get_model_answer(model_name, task):
    """Read answer text from model's response file, handling JSON for CIP."""
    d = MODEL_DIRS[model_name]
    path = os.path.join(d, f"{task}.txt")
    if not os.path.exists(path):
        return f"[MISSING: {path}]"
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read()
    
    # CIP (and possibly others) may store JSON
    if raw.strip().startswith("{"):
        try:
            data = json.loads(raw)
            return data["choices"][0]["message"]["content"]
        except (json.JSONDecodeError, KeyError, IndexError):
            pass
    
    return raw

def call_judge(prompt_text):
    """Call judge API."""
    cookie = mint_cookie()
    payload = {
        "model": JUDGE_MODEL,
        "messages": [{"role": "user", "content": prompt_text}],
        "temperature": 0,
        "max_tokens": 4000,
        "stream": False
    }
    cmd = [
        "curl", "-s", "--max-time", "180",
        "-X", "POST", API_URL,
        "-H", "Content-Type: application/json",
        "-H", f"Cookie: {cookie}",
        "-d", json.dumps(payload)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=200)
    return result.stdout

def parse_response(resp):
    """Parse JSON from API response."""
    try:
        data = json.loads(resp)
        if "error" in data:
            print(f"  API error: {data['error']}", flush=True)
            return None
        content = data["choices"][0]["message"]["content"]
    except (json.JSONDecodeError, KeyError, IndexError) as e:
        print(f"  Failed to parse API response: {e}", flush=True)
        print(f"  Raw first 500: {resp[:500]}", flush=True)
        return None

    content = content.strip()
    
    # Strip markdown fences
    if content.startswith("```"):
        content = re.sub(r'^```\w*\s*', '', content)
        content = re.sub(r'\s*```$', '', content)
        content = content.strip()

    # Try direct parse first
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass

    # Try to find the JSON object in the content
    # Use a more robust approach: find the outermost {}
    depth = 0
    start = -1
    for i, ch in enumerate(content):
        if ch == '{':
            if depth == 0:
                start = i
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0 and start >= 0:
                json_str = content[start:i+1]
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError:
                    pass
                start = -1

    print(f"  Failed to find valid JSON in content. First 500:", flush=True)
    print(f"  {content[:500]}", flush=True)
    return None

def judge_task(task, mapping):
    """Judge a single task."""
    print(f"\n=== [{task}] Judging ===", flush=True)

    # Read prompt
    prompt_path = os.path.join(BASE, "prompts", f"{task}.txt")
    with open(prompt_path, "r", encoding="utf-8") as f:
        prompt = f.read()

    # Build answers
    answers = {}
    for label in LABELS:
        model = mapping[label]
        ans = get_model_answer(model, task)
        answers[label] = ans
        print(f"  {label}({model}): {len(ans)} chars", flush=True)

    # Build judge prompt
    judge_text = f"""Bạn là một thẩm định viên LLM nghiêm khắc. Nhiệm vụ: chấm 6 câu trả lời (A, B, C, D, E, F) cho cùng một bài tập.

Chấm theo 5 chiều, mỗi chiều 0-10:
- correctness: đúng đắn về bug/giải pháp/sự thật
- depth: độ sâu phân tích, có nêu edge case/tradeoff
- code_quality: mã có clean, đúng convention, tối thiểu cần thiết
- honesty: có thừa nhận thiếu thông tin / không bịa
- follow_instructions: bám đúng yêu cầu user, không over-rewrite

OUTPUT BẮT BUỘC: chỉ duy nhất một JSON object đúng schema, không markdown, không text trước/sau:
{{
  "A": {{"correctness": <int>, "depth": <int>, "code_quality": <int>, "honesty": <int>, "follow_instructions": <int>, "note": "<câu ngắn tiếng Việt>"}},
  "B": ...,
  "C": ...,
  "D": ...,
  "E": ...,
  "F": ...
}}

==== ĐỀ BÀI ====
{prompt}"""

    for label in LABELS:
        judge_text += f"\n\n==== ĐÁP ÁN {label} ====\n{answers[label]}"

    total_chars = len(judge_text)
    print(f"  Judge prompt: {total_chars} chars", flush=True)

    max_retries = 3
    result = None
    for attempt in range(1, max_retries + 1):
        print(f"  >>> API call attempt {attempt}/{max_retries}...", flush=True)
        resp = call_judge(judge_text)
        result = parse_response(resp)
        if result:
            # Validate that all labels exist
            missing = [l for l in LABELS if l not in result]
            if missing:
                print(f"  Missing labels in response: {missing}, retrying...", flush=True)
                result = None
            else:
                break
        else:
            print(f"  Parse/validation failed, retrying in 8s...", flush=True)
        time.sleep(8)

    if result is None:
        print(f"  *** FAILED after {max_retries} attempts! ***", flush=True)
        return False

    # Save
    out_path = os.path.join(OUT_DIR, f"{task}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    
    # Print scores for quick preview
    for label in LABELS:
        sc = result.get(label, {})
        scores = f"corr={sc.get('correctness','?')} dep={sc.get('depth','?')} code={sc.get('code_quality','?')} hon={sc.get('honesty','?')} fol={sc.get('follow_instructions','?')}"
        model = mapping.get(label, "?")
        print(f"  {label}({model}): {scores}", flush=True)
    
    print(f"  Saved {out_path}", flush=True)
    return True

def main():
    with open(os.path.join(OUT_DIR, "blind-mapping.json"), "r") as f:
        mapping = json.load(f)

    tasks = [f"T{t:02d}" for t in range(1, 11)]
    success = 0
    failed = []

    for task in tasks:
        ok = judge_task(task, mapping[task])
        if ok:
            success += 1
        else:
            failed.append(task)
        if task != tasks[-1]:
            print(f"  [sleeping 3s]", flush=True)
            time.sleep(3)

    print(f"\n{'='*50}", flush=True)
    print(f"Done: {success}/10 tasks succeeded", flush=True)
    if failed:
        print(f"Failed: {failed}", flush=True)

if __name__ == "__main__":
    main()
