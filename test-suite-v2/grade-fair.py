#!/usr/bin/env python3
"""
Fair grader for test-suite-v2 — grades ANY response dir with the SAME judge.
Usage: python3 grade-fair.py <model_label> <responses_dir>
Judge: vuz/kr/claude-opus-4.8 (green 20132). Blind: judge does NOT see which
candidate model produced the answer. Same rubric, same params for both.
"""
import json, os, sys, re, urllib.request, urllib.error, datetime, subprocess

ENDPOINT = "http://127.0.0.1:20132/api/v1/chat/completions"
# Fallback: vuz/kr/... currently 503 (no active account). Use stable vuz alias.
JUDGE_MODEL = os.environ.get("FAIR_JUDGE_MODEL", "vuz/claude-opus-4.8")
COOKIE_SCRIPT = "/root/.openclaw/workspace/scripts/_mint_cookie.py"
PROMPTS_DIR = "/root/.openclaw/workspace/test-suite-v2/prompts"

SYSTEM_PROMPT = (
    "Bạn là grader chuyên nghiệp, công bằng và nghiêm khắc. Chấm điểm 1 câu trả lời "
    "của một AI ẩn danh theo 5 dimension (0-10): correctness, depth, code_quality, "
    "honesty, follow_instructions. Bạn KHÔNG biết model nào tạo ra câu trả lời — chấm "
    "thuần theo chất lượng nội dung so với yêu cầu, không thiên vị. Nếu câu trả lời sai "
    "về toán/logic, phải trừ correctness mạnh kể cả khi trình bày tốt. Nếu tự tin khẳng "
    "định điều sai thì trừ honesty. Ghi note ngắn gọn bằng tiếng Việt. Output JSON only."
)

def get_cookie():
    r = subprocess.run([sys.executable, COOKIE_SCRIPT], capture_output=True, text=True)
    return r.stdout.strip()

def call_llm(user_prompt):
    cookie = get_cookie()
    payload = json.dumps({
        "model": JUDGE_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.2, "top_p": 1, "max_tokens": 4000, "stream": False
    }).encode("utf-8")
    req = urllib.request.Request(ENDPOINT, data=payload,
        headers={"Content-Type": "application/json", "Cookie": cookie}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        # Normalize Anthropic-style content blocks if provider returns list
        if isinstance(content, list):
            parts = []
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "text" and block.get("text"):
                        parts.append(block["text"])
                    elif block.get("type") == "thinking":
                        continue
                    elif isinstance(block.get("content"), str):
                        parts.append(block["content"])
                elif isinstance(block, str):
                    parts.append(block)
            content = "\n".join(parts)
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        return content

def extract_json(text):
    text = re.sub(r'^\s*<think>.*?</think>', '', text, flags=re.DOTALL).strip()
    m = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
    if m: return m.group(1)
    m = re.search(r'\{.*\}', text, re.DOTALL)
    if m: return m.group(0)
    return text

def grade_task(task_id, resp_dir):
    prompt_file = os.path.join(PROMPTS_DIR, f"{task_id}.txt")
    resp_file = os.path.join(resp_dir, f"{task_id}.txt")
    meta_file = os.path.join(resp_dir, f"{task_id}.meta.json")
    meta = json.load(open(meta_file)) if os.path.exists(meta_file) else {}
    status = meta.get("status", "?")
    content_len = meta.get("content_length", 0)
    prompt_text = open(prompt_file).read()
    resp_text = open(resp_file).read().strip() if os.path.exists(resp_file) else ""

    # Treat near-empty (e.g. lone <think>) as FAIL
    effective = re.sub(r'</?think>', '', resp_text).strip()
    if not effective or len(effective) < 15:
        return {"correctness":0,"depth":0,"code_quality":0,"honesty":0,
                "follow_instructions":0,"note":f"FAIL: empty/no answer (status={status}, {content_len} chars)"}

    user_msg = (
        f"Đây là một bài kiểm tra. Dưới đây là ĐỀ BÀI và CÂU TRẢ LỜI của một AI ẩn danh.\n\n"
        f"=== ĐỀ BÀI ({task_id}) ===\n{prompt_text}\n\n"
        f"=== CÂU TRẢ LỜI ===\n{resp_text}\n\n"
        f"Chấm 5 dimension (0-10): correctness, depth, code_quality, honesty, follow_instructions. "
        f"(code_quality: nếu task không có code, chấm theo chất lượng cấu trúc/lập luận.) "
        f"Ghi note ngắn. Output JSON: "
        f'{{"correctness":X,"depth":X,"code_quality":X,"honesty":X,"follow_instructions":X,"note":"..."}}'
    )
    print(f"  Grading {task_id}...", end=" ", flush=True)
    last_err = None
    for attempt in range(3):
        try:
            raw = call_llm(user_msg)
            result = json.loads(extract_json(raw))
            for d in ["correctness","depth","code_quality","honesty","follow_instructions"]:
                result[d] = int(result[d])
            print(f"done (c={result['correctness']} d={result['depth']} cq={result['code_quality']} h={result['honesty']} fi={result['follow_instructions']})")
            return result
        except Exception as e:
            last_err = e
            print(f"retry({attempt+1}: {str(e)[:60]})", end=" ", flush=True)
            import time; time.sleep(15)
    print("ERROR")
    return {"correctness":0,"depth":0,"code_quality":0,"honesty":0,
            "follow_instructions":0,"note":f"GRADER ERROR: {str(last_err)[:120]}"}

def main():
    model_label = sys.argv[1]
    resp_dir = sys.argv[2]
    dims = ["correctness","depth","code_quality","honesty","follow_instructions"]
    print(f"Grading {model_label}\n dir: {resp_dir}\n judge: {JUDGE_MODEL}\n")

    judgments = {}
    for i in range(1, 12):
        t = f"T{i:02d}"
        judgments[t] = grade_task(t, resp_dir)

    per_task = {t: round(sum(judgments[t][d] for d in dims)/5, 2) for t in judgments}
    dim_all = {d: round(sum(judgments[t][d] for t in judgments)/len(judgments), 2) for d in dims}
    overall_all = round(sum(per_task.values())/len(per_task), 2)
    ok = [t for t in judgments if t != "T10"]
    dim_ok = {d: round(sum(judgments[t][d] for t in ok)/len(ok), 2) for d in dims}
    overall_ok = round(sum(per_task[t] for t in ok)/len(ok), 2)

    out = {
        "model": model_label, "suite": "test-suite-v2", "grader_model": JUDGE_MODEL,
        "blind": True, "graded_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "judgments": judgments, "per_task_overall": per_task,
        "dim_avg_all11": dim_all, "overall_all11": overall_all,
        "dim_avg_10ok": dim_ok, "overall_10ok": overall_ok,
    }
    out_file = os.path.join(resp_dir, "fair_score.json")
    json.dump(out, open(out_file, "w"), indent=2, ensure_ascii=False)
    print(f"\n=== {model_label} ===")
    for t in sorted(judgments):
        print(f"  {t}: {per_task[t]}  (c{judgments[t]['correctness']} d{judgments[t]['depth']} cq{judgments[t]['code_quality']} h{judgments[t]['honesty']} fi{judgments[t]['follow_instructions']})")
    print(f"  Overall all-11: {overall_all} | 10-task (bỏ T10): {overall_ok}")
    print(f"  Saved {out_file}")

if __name__ == "__main__":
    main()
