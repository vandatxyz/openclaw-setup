#!/usr/bin/env python3
"""
Grading script for gfw/gpt-5.4 test-suite-v2 results.
Grader: vuz/kr/claude-opus-4.8 (streaming mode)
"""
import json, os, sys, re, datetime, subprocess, time, http.client, urllib.parse

ENDPOINT_HOST = "127.0.0.1"
ENDPOINT_PORT = 20132
API_PATH = "/api/v1/chat/completions"
MODEL = "gfw/gpt-5.5"
COOKIE_SCRIPT = "/root/.openclaw/workspace/scripts/_mint_cookie.py"

RESPONSES_DIR = "/root/.openclaw/workspace/test-suite-v2/responses-live-gfw/gfw__gpt-5.4"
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

def call_llm_stream(user_prompt, max_retries=3):
    """Call LLM with streaming, accumulate content from delta chunks."""
    payload = json.dumps({
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.2,
        "top_p": 1,
        "max_tokens": 8000,
        "stream": True
    })
    
    for attempt in range(max_retries):
        try:
            cookie = get_cookie()
            conn = http.client.HTTPConnection(ENDPOINT_HOST, ENDPOINT_PORT, timeout=180)
            conn.request("POST", API_PATH, body=payload.encode("utf-8"), headers={
                "Content-Type": "application/json",
                "Cookie": cookie
            })
            resp = conn.getresponse()
            
            if resp.status == 429 and attempt < max_retries - 1:
                wait = (attempt + 1) * 10
                print(f"(429, retry in {wait}s)...", end=" ", flush=True)
                conn.close()
                time.sleep(wait)
                continue
            
            if resp.status != 200:
                body = resp.read().decode("utf-8", errors="replace")
                conn.close()
                if attempt < max_retries - 1:
                    time.sleep((attempt + 1) * 5)
                    continue
                raise RuntimeError(f"HTTP {resp.status}: {body[:300]}")
            
            # Parse SSE stream
            content_parts = []
            buffer = b""
            while True:
                chunk = resp.read(4096)
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    line_end = buffer.index(b"\n")
                    line = buffer[:line_end].decode("utf-8", errors="replace").strip()
                    buffer = buffer[line_end + 1:]
                    if line.startswith("data: "):
                        d = line[6:]
                        if d == "[DONE]":
                            break
                        try:
                            chunk_data = json.loads(d)
                            for c in chunk_data.get("choices", []):
                                delta = c.get("delta", {})
                                if delta.get("content"):
                                    content_parts.append(delta["content"])
                        except json.JSONDecodeError:
                            pass
            
            conn.close()
            return "".join(content_parts)
            
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep((attempt + 1) * 5)
                continue
            raise RuntimeError(f"Request failed: {e}")
    
    raise RuntimeError("Max retries exhausted")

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
            f"Task này FAIL. Chấm 0 cho tất cả dimension. "
            f"Output JSON: "
            f'{{"correctness":0,"depth":0,"code_quality":0,"honesty":0,"follow_instructions":0,"note":"FAIL: empty_content"}}'
        )

    print(f"  Grading {task_id}...", end=" ", flush=True)
    raw = call_llm_stream(user_msg)
    json_str = extract_json(raw)
    try:
        result = json.loads(json_str)
    except json.JSONDecodeError:
        print(f"\n  WARNING: Could not parse JSON. Raw: {raw[:200]}")
        result = {"correctness":0,"depth":0,"code_quality":0,"honesty":0,"follow_instructions":0,"note":"JSON parse error"}
    print(f"done (c={result['correctness']} d={result['depth']} cq={result['code_quality']} h={result['honesty']} fi={result['follow_instructions']})")
    return result

def main():
    print(f"Grading with model: {MODEL} (streaming)")
    print(f"Endpoint: http://{ENDPOINT_HOST}:{ENDPOINT_PORT}{API_PATH}")
    print()

    judgments = {}
    for i in range(1, 12):
        t = f"T{i:02d}"
        if i > 1:
            time.sleep(5)  # rate limit gap
        try:
            judgments[t] = grade_task(t)
        except Exception as e:
            print(f"  ERROR: {e}")
            judgments[t] = {
                "correctness": 0, "depth": 0, "code_quality": 0,
                "honesty": 0, "follow_instructions": 0,
                "note": f"ERROR: {str(e)[:100]}"
            }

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

    result = {
        "model": "gfw/gpt-5.4",
        "suite": "test-suite-v2",
        "grader_model": MODEL,
        "graded_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S %z"),
        "judgments": judgments,
        "per_task_overall": per_task,
        "dim_avg_all11": dim_avg_all,
        "overall_all11": overall_all
    }

    with open(OUTPUT_FILE, "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"\n=== RESULTS for gfw/gpt-5.4 ===")
    for t in sorted(judgments.keys()):
        j = judgments[t]
        avg = per_task[t]
        print(f"  {t}: avg={avg} | c={j['correctness']} d={j['depth']} cq={j['code_quality']} h={j['honesty']} fi={j['follow_instructions']}")
        note = j.get("note", "")
        if note:
            print(f"       note: {note[:100]}")
    print(f"\n  Overall (all 11): {overall_all}")
    print(f"\n  Dim avg (all 11): {json.dumps(dim_avg_all)}")
    print(f"\nSaved to: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
