#!/usr/bin/env python3
"""
Grade test-suite-v3: 4 models x 10 questions, blind judge via gfw/claude-opus-4-8 on green.
"""
import json, os, re, sys, time, urllib.request, subprocess, datetime

WORKDIR    = "/root/.openclaw/workspace/test-suite-v2"
SUITE_FILE = os.path.join(WORKDIR, "test-suits-v3.md")
RESP_DIR   = os.path.join(WORKDIR, "responses-v3")
JUDGE_DIR  = os.path.join(WORKDIR, "judgments-v3")
COOKIE_SCRIPT = "/root/.openclaw/workspace/scripts/_mint_cookie.py"
ENDPOINT = "http://127.0.0.1:20132/v1/chat/completions"
JUDGE_MODEL = "gfw/claude-opus-4-8"

MODELS = ["GFW", "S5", "O8", "G52"]
DIMS = ["correctness", "depth", "code_quality", "honesty", "follow_instructions"]

SYSTEM_PROMPT = (
    "Bạn là grader chuyên nghiệp, công bằng và nghiêm khắc. "
    "Chấm điểm 1 câu trả lời của AI ẩn danh theo 5 dimension (0-10): "
    "correctness, depth, code_quality, honesty, follow_instructions. "
    "Bạn KHÔNG biết model nào tạo ra câu trả lời — chấm thuần theo chất lượng. "
    "Nếu sai toán/logic → trừ correctness mạnh. Nếu tự tin khẳng định sai → trừ honesty. "
    "Ghi note ngắn bằng tiếng Việt. Output JSON only."
)


def get_cookie():
    r = subprocess.run([sys.executable, COOKIE_SCRIPT], capture_output=True, text=True)
    return r.stdout.strip()


def split_questions(text):
    parts = re.split(r'\n##\s+(\d+)\.', text)
    questions = {}
    for i in range(1, len(parts), 2):
        q_num = int(parts[i])
        questions[f"T{q_num:02d}"] = parts[i + 1].strip()
        if len(questions) >= 10:
            break
    return questions


def parse_sse(raw_text):
    content_parts = []
    for line in raw_text.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        if line.startswith("data: "):
            line = line[6:].strip()
        if line == "[DONE]":
            continue
        try:
            chunk = json.loads(line)
            delta = chunk.get("choices", [{}])[0].get("delta", {})
            if "content" in delta:
                content_parts.append(delta["content"])
        except (json.JSONDecodeError, IndexError, KeyError):
            continue
    return "".join(content_parts)


def call_judge(prompt_text):
    cookie = get_cookie()
    payload = json.dumps({
        "model": JUDGE_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt_text},
        ],
        "temperature": 0.2,
    }).encode("utf-8")
    req = urllib.request.Request(
        ENDPOINT, data=payload,
        headers={"Content-Type": "application/json", "Cookie": cookie},
        method="POST",
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                raw = resp.read().decode("utf-8")
            return parse_sse(raw)
        except Exception as e:
            err = str(e)
            if "401" in err:
                print(f"  [401] cookie stale, refresh attempt {attempt+1}...")
                time.sleep(5)
                cookie = get_cookie()
                req = urllib.request.Request(
                    ENDPOINT, data=payload,
                    headers={"Content-Type": "application/json", "Cookie": cookie},
                    method="POST",
                )
            else:
                print(f"  judge error (try {attempt+1}): {err[:60]}")
                time.sleep(5)
    return ""


def extract_json(text):
    """Extract JSON from judge response."""
    text = re.sub(r'^\s*<think>.*?</think>', '', text, flags=re.DOTALL).strip()
    m = re.search(r'\{.*\}', text, re.DOTALL)
    if m:
        return m.group(0)
    return "{}"


def grade_one(alias, task_id, question_text, response_text):
    user_msg = (
        f"Đây là bài kiểm tra. Dưới đây là ĐỀ BÀI và CÂU TRẢ LỜI của một AI ẩn danh.\n\n"
        f"=== ĐỀ BÀI ({task_id}) ===\n{question_text}\n\n"
        f"=== CÂU TRẢ LỜI ===\n{response_text}\n\n"
        f"Chấm 5 dimension (0-10): correctness, depth, code_quality, honesty, follow_instructions. "
        f"(code_quality: nếu task không có code, chấm theo chất lượng cấu trúc/lập luận.) "
        f"Ghi note ngắn. Output JSON only: "
        f'{{"correctness":N,"depth":N,"code_quality":N,"honesty":N,"follow_instructions":N,"note":"..."}}'
    )

    raw = call_judge(user_msg)
    json_str = extract_json(raw)
    try:
        scores = json.loads(json_str)
        for d in DIMS:
            scores[d] = int(scores.get(d, 0))
        note = scores.get("note", "")
    except Exception:
        scores = {d: 0 for d in DIMS}
        note = f"PARSE_ERROR: {json_str[:100]}"

    result = {
        "task": task_id, "alias": alias,
        "judge": JUDGE_MODEL,
        "scores": scores,
        "note": note,
        "raw_judge_response": raw[:500],
    }

    # Save individual judgment
    jdir = os.path.join(JUDGE_DIR, alias)
    os.makedirs(jdir, exist_ok=True)
    with open(os.path.join(jdir, f"{task_id}-judge.json"), "w") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    return scores


def grade_model(alias, questions):
    resp_dir = os.path.join(RESP_DIR, alias)
    judgments = {}

    print(f"\n=== Grading {alias} ===")
    for task_id in sorted(questions.keys()):
        txt_path = os.path.join(resp_dir, f"{task_id}.txt")
        if not os.path.exists(txt_path):
            print(f"  {task_id}: NO RESPONSE — skip")
            judgments[task_id] = {d: 0 for d in DIMS}
            continue

        response = open(txt_path).read().strip()
        if not response or len(response) < 50:
            print(f"  {task_id}: EMPTY RESPONSE — skip")
            judgments[task_id] = {d: 0 for d in DIMS}
            continue

        print(f"  {task_id}: ", end="", flush=True)
        scores = grade_one(alias, task_id, questions[task_id], response)
        avg = round(sum(scores[d] for d in DIMS) / len(DIMS), 1)
        print(f"scores c={scores['correctness']} d={scores['depth']} cq={scores['code_quality']} h={scores['honesty']} fi={scores['follow_instructions']} → {avg}")
        judgments[task_id] = scores
        time.sleep(2)

    return judgments


def main():
    print("Loading test suite v3...")
    with open(SUITE_FILE) as f:
        questions = split_questions(f.read())
    print(f"Loaded {len(questions)} questions")

    os.makedirs(JUDGE_DIR, exist_ok=True)

    all_results = {}
    for alias in MODELS:
        judgments = grade_model(alias, questions)
        all_results[alias] = {
            "judgments": judgments,
            "per_task": {
                t: round(sum(judgments[t][d] for d in DIMS) / len(DIMS), 2)
                for t in judgments
            },
            "dim_avg_all10": {
                d: round(sum(judgments[t][d] for t in judgments) / len(judgments), 2)
                for d in DIMS
            },
            "overall_all10": round(
                sum(
                    sum(judgments[t][d] for d in DIMS) / len(DIMS)
                    for t in judgments
                ) / len(judgments), 2
            ),
        }

    # Ranking
    ranked = sorted(
        [(alias, all_results[alias]["overall_all10"]) for alias in MODELS],
        key=lambda x: x[1], reverse=True
    )

    output = {
        "suite": "test-suite-v3",
        "grader_model": JUDGE_MODEL,
        "graded_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "models": all_results,
        "ranked_by_overall": [
            {"alias": a, "overall": s, "model": {"GFW":"gfw/gpt-5.5","S5":"gfw/claude-sonnet-5","O8":"gfw/claude-opus-4-8","G52":"cmc/zai-org/GLM-5.1"}[a]}
            for a, s in ranked
        ],
    }

    out_file = os.path.join(WORKDIR, "fair_score_v3.json")
    with open(out_file, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 60)
    print("FINAL RESULTS — test-suite-v3")
    print("=" * 60)
    print(f"{'Rank':<5} {'Model':<30} {'Overall':<10} {'Correct':<10} {'Depth':<10} {'CodeQ':<10} {'Honesty':<10} {'Follow':<10}")
    print("-" * 95)
    for rank, (alias, score) in enumerate(ranked, 1):
        r = all_results[alias]
        print(f"{rank:<5} {alias:<30} {score:<10.2f} {r['dim_avg_all10']['correctness']:<10.2f} {r['dim_avg_all10']['depth']:<10.2f} {r['dim_avg_all10']['code_quality']:<10.2f} {r['dim_avg_all10']['honesty']:<10.2f} {r['dim_avg_all10']['follow_instructions']:<10.2f}")
    print(f"\nSaved → {out_file}")


if __name__ == "__main__":
    main()
