#!/usr/bin/env python3
"""
test-suite-v3 benchmark runner.
- Splits test-suits-v3.md into 10 questions.
- Calls each model per question via 9router.
- GFW uses blue (20128 SSE streaming format).
- S5, O8, G52 use green (20132 non-stream format).
- Saves responses to responses-v3/<label>/T01..T10.{txt,meta.json}
"""
import json, os, re, sys, time, urllib.request, subprocess, datetime

WORKDIR    = "/root/.openclaw/workspace/test-suite-v2"
SUITE_FILE = os.path.join(WORKDIR, "test-suits-v3.md")
RESP_DIR   = os.path.join(WORKDIR, "responses-v3")
COOKIE_SCRIPT = "/root/.openclaw/workspace/scripts/_mint_cookie.py"
BLUE_ENDPOINT = "http://127.0.0.1:20128/v1/chat/completions"
GREEN_ENDPOINT = "http://127.0.0.1:20132/v1/chat/completions"

MODELS = {
    # S5 → gfw/claude-sonnet-5 (cmc-hosted, green)
    "S5":  {"model": "gfw/claude-sonnet-5",           "endpoint": GREEN_ENDPOINT},
    # O8 → gfw/claude-opus-4-8 (green)
    "O8":  {"model": "gfw/claude-opus-4-8",            "endpoint": GREEN_ENDPOINT},
    # G52 → cmc/zai-org/GLM-5.1 (green)
    "G52": {"model": "cmc/zai-org/GLM-5.1",            "endpoint": GREEN_ENDPOINT},
    # GFW → gfw/gpt-5.5 (blue, original requested model)
    "GFW": {"model": "gfw/gpt-5.5",                    "endpoint": BLUE_ENDPOINT},
}

SYSTEM_PROMPT = (
    "Bạn là một model AI đang được đánh giá năng lực tổng hợp. "
    "Hãy trả lời chính xác, có giải thích, có kiểm tra edge case khi cần, "
    "và không chỉ đưa kết luận cuối cùng. "
    "Với câu logic/toán: trình bày từng bước suy luận. "
    "Với câu code: viết code Python chạy được, phân tích độ phức tạp, nêu edge case. "
    "Với câu mở: nêu giả định rõ ràng, tránh khẳng định quá mức. "
    "Không cần chain-of-thought nội bộ quá dài, nhưng phải giải thích đủ để kiểm chứng được kết luận."
)


def get_cookie():
    r = subprocess.run([sys.executable, COOKIE_SCRIPT], capture_output=True, text=True)
    return r.stdout.strip()


def split_questions(text):
    """Split v3 markdown into (num, text) for questions 1..10."""
    parts = re.split(r'\n##\s+(\d+)\.', text)
    questions = []
    for i in range(1, len(parts), 2):
        q_num = int(parts[i])
        q_text = parts[i + 1].strip()
        questions.append((q_num, q_text))
        if len(questions) >= 10:
            break
    return questions


def parse_response_blue(raw_text):
    """Parse SSE streaming response from blue (20128)."""
    content_parts = []
    usage = {}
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
        except json.JSONDecodeError:
            continue
        delta = chunk.get("choices", [{}])[0].get("delta", {})
        if "content" in delta:
            content_parts.append(delta["content"])
        if "usage" in chunk:
            usage = chunk["usage"]
    return "".join(content_parts), usage


def parse_response_green(raw_text):
    """Parse non-stream JSON response from green (20132) — Anthropic content array format."""
    try:
        d = json.loads(raw_text)
        usage = d.get("usage", {})
        content_blocks = d.get("content", [])
        if isinstance(content_blocks, list):
            text = "".join(b.get("text", "") for b in content_blocks if b.get("type") == "text")
        elif isinstance(content_blocks, str):
            text = content_blocks
        else:
            text = ""
        # Also try OpenAI-compatible format
        if not text and "choices" in d:
            text = d["choices"][0]["message"]["content"]
        return text, usage
    except json.JSONDecodeError:
        return "", {}


def call_model(alias, model_id, endpoint, prompt_text, question_id):
    out_dir   = os.path.join(RESP_DIR, alias)
    os.makedirs(out_dir, exist_ok=True)
    out_file  = os.path.join(out_dir, f"{question_id}.txt")
    meta_file = os.path.join(out_dir, f"{question_id}.meta.json")

    # Skip if already has a good response (>100 chars)
    if os.path.exists(out_file) and os.path.exists(meta_file):
        try:
            meta = json.load(open(meta_file))
            if meta.get("status") == "ok" and meta.get("chars", 0) > 100:
                print(f"  {question_id} exists ({meta['chars']}c, {meta['duration_s']}s), skip")
                return
        except Exception:
            pass

    cookie = get_cookie()
    payload = json.dumps({
        "model": model_id,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": prompt_text},
        ],
        "temperature": 0.2,
        "top_p": 1,
        "max_tokens": 16000,
    }).encode("utf-8")

    req = urllib.request.Request(
        endpoint, data=payload,
        headers={"Content-Type": "application/json", "Cookie": cookie},
        method="POST",
    )

    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            raw_text = resp.read().decode("utf-8")

        # Parse based on endpoint
        if "20128" in endpoint:
            content, usage = parse_response_blue(raw_text)
        else:
            content, usage = parse_response_green(raw_text)

        duration = round(time.time() - start, 1)

        if not content or len(content.strip()) < 50:
            print(f"  {question_id} EMPTY/TOO_SHORT ({len(content)}c, {duration}s)")
            return

        with open(out_file, "w") as f:
            f.write(content)
        meta = {
            "task": question_id, "alias": alias, "model": model_id,
            "duration_s": duration, "usage": usage, "status": "ok",
            "chars": len(content),
            "timestamp": datetime.datetime.now().isoformat(),
        }
        with open(meta_file, "w") as f:
            json.dump(meta, f, indent=2)
        print(f"  {question_id} OK ({duration}s, {len(content)}c)")

    except Exception as e:
        print(f"  {question_id} ERROR: {str(e)[:100]}")


def main():
    print("Loading test suite v3...")
    with open(SUITE_FILE) as f:
        full_text = f.read()

    questions = split_questions(full_text)
    print(f"Found {len(questions)} questions")
    os.makedirs(RESP_DIR, exist_ok=True)

    total_ok = 0
    for alias, cfg in MODELS.items():
        model_id = cfg["model"]
        endpoint = cfg["endpoint"]
        print(f"\n=== {alias} → {model_id} ({endpoint}) ===")
        for q_num, q_text in questions:
            call_model(alias, model_id, endpoint, q_text, f"T{q_num:02d}")

    print("\n=== All done ===")
    for alias in MODELS:
        n = len([f for f in os.listdir(os.path.join(RESP_DIR, alias))
                 if f.endswith(".txt")]) if os.path.isdir(os.path.join(RESP_DIR, alias)) else 0
        total_ok += n
        print(f"  {alias}: {n}/10 responses")
    print(f"Total: {total_ok}/{len(MODELS)*10}")


if __name__ == "__main__":
    main()
