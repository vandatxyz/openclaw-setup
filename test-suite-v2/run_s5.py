#!/usr/bin/env python3
"""Run benchmark for model S5 (gfw/claude-sonnet-5) against test-suite-v3."""

import os
import re
import json
import time
import uuid
import urllib.request
import urllib.parse
import subprocess
from pathlib import Path

# --- config ---
TEST_SUITE_PATH = "/root/.openclaw/workspace/test-suite-v2/test-suits-v3.md"
RESPONSES_DIR = "/root/.openclaw/workspace/test-suite-v2/responses-v3/S5"
ENDPOINT = "http://127.0.0.1:20132/v1/chat/completions"
MODEL = "gfw/claude-sonnet-5"
COOKIE_SCRIPT = "/root/.openclaw/workspace/scripts/_mint_cookie.py"

# --- helpers ---

def get_cookie():
    cmd = ["python3", COOKIE_SCRIPT]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def get_auth_header(cookie):
    return {"Content-Type": "application/json", "Cookie": cookie}


def split_questions(text):
    return re.split(r"\n##\s+(\d+)\.", text)


def send_question(question_text, cookie):
    system_prompt = (
        "Bạn là một model AI đang được đánh giá năng lực tổng hợp. "
        "Hãy trả lời câu hỏi một cách chính xác, có giải thích, có kiểm tra edge case khi cần, "
        "và không chỉ đưa kết luận cuối cùng. "
        "Với câu logic/toán: trình bày từng bước suy luận. "
        "Với câu code: viết code Python chạy được, phân tích độ phức tạp, nêu edge case. "
        "Với câu mở: nêu giả định rõ ràng, tránh khẳng định quá mức. "
        "Không cần trình bày chain-of-thought nội bộ quá dài, nhưng phải giải thích đủ để người chấm kiểm chứng được kết luận."
    )
    body = json.dumps({
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question_text.strip()},
        ],
        "temperature": 0.2,
    }).encode("utf-8")

    req = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers=get_auth_header(cookie),
        method="POST",
    )

    collected = ""
    token_info = {}
    with urllib.request.urlopen(req) as r:
        raw = r.read().decode("utf-8")
        # Parse SSE: all chunks on lines starting with 'data: '
        for line in raw.split("\n"):
            line = line.strip()
            if not line:
                continue
            if line.startswith("data: "):
                payload_str = line[len("data: ") :]
                try:
                    chunk = json.loads(payload_str)
                except json.JSONDecodeError:
                    continue
                # Accumulate content
                choices = chunk.get("choices") or []
                if choices:
                    delta = choices[0].get("delta") or {}
                    content = delta.get("content")
                    if content:
                        collected += content
                # Captures usage from the last chunk
                if "usage" in chunk:
                    token_info = chunk["usage"]
    return collected, token_info


def main():
    os.makedirs(RESPONSES_DIR, exist_ok=True)

    text = Path(TEST_SUITE_PATH).read_text(encoding="utf-8")
    blocks = split_questions(text)
    # blocks[0] = preamble before Q1, blocks[1] = "1", blocks[2] = Q1 body, ...
    questions = []
    for i in range(1, len(blocks), 2):
        idx = blocks[i].strip()
        body = blocks[i + 1] if i + 1 < len(blocks) else ""
        questions.append((f"Q{idx}", f"## {idx}.\n{body.strip()}"))

    print(f"Parsed {len(questions)} questions from test suite")

    # Get cookie once, refresh if needed
    cookie = get_cookie()
    print(f"Got cookie (first 20 chars): {cookie[:20]}...")

    valid_count = 0

    for task_id, qtext in questions:
        out_path = Path(RESPONSES_DIR) / f"{task_id}.txt"
        meta_path = Path(RESPONSES_DIR) / f"{task_id}.meta.json"

        # skip if valid response already exists
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text())
                if meta.get("status") == "ok" and int(meta.get("chars", 0)) > 100:
                    print(f"[{task_id}] SKIP (exists, chars={meta.get('chars')})")
                    valid_count += 1
                    continue
            except Exception:
                pass

        print(f"[{task_id}] Requesting...")
        t0 = time.time()
        try:
            response, usage = send_question(qtext, cookie)
            duration_s = round(time.time() - t0, 3)
            chars = len(response)
            truncated = chars < 50

            out_path.write_text(response, encoding="utf-8")
            status = "ok" if chars > 100 and not truncated else "fail"
            if status == "ok":
                valid_count += 1
                print(f"[{task_id}] OK chars={chars} duration={duration_s}s usage={usage}")
            else:
                print(
                    f"[{task_id}] FAIL chars={chars} duration={duration_s}s usage={usage}"
                )
            meta = {
                "task": task_id,
                "alias": "S5",
                "model": MODEL,
                "duration_s": duration_s,
                "usage": usage,
                "status": status,
                "chars": chars,
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            duration_s = round(time.time() - t0, 3)
            print(f"[{task_id}] ERROR: {e}")
            meta_path.write_text(
                json.dumps(
                    {
                        "task": task_id,
                        "alias": "S5",
                        "model": MODEL,
                        "duration_s": duration_s,
                        "usage": {},
                        "status": "error",
                        "chars": 0,
                        "error": str(e),
                        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

    print(f"\n=== DONE: {valid_count}/10 questions with valid response (chars > 100) ===")


if __name__ == "__main__":
    main()
