#!/usr/bin/env python3
"""Run benchmark for model O8 (gfw/claude-opus-4-8) against test-suite-v3."""

import re
import json
import time
import os
import sys
from pathlib import Path
from urllib import request as urllib_request
from datetime import datetime, timezone

ENDPOINT = "http://127.0.0.1:20132/v1/chat/completions"
MODEL = "gfw/claude-opus-4-8"
ALIAS = "O8"
TASK = "test-suite-v3"
QUESTIONS_DIR = Path("responses-v3") / ALIAS
QUESTIONS_DIR.mkdir(parents=True, exist_ok=True)
TEST_FILE = Path("test-suits-v3.md")


def get_cookie() -> str:
    import subprocess
    p = subprocess.run(
        ["python3", "/root/.openclaw/workspace/scripts/_mint_cookie.py"],
        capture_output=True, text=True
    )
    cookie = p.stdout.strip()
    if not cookie:
        raise RuntimeError(f"Cookie mint failed: {p.stderr}")
    return cookie


def call_api(question: str, cookie: str) -> tuple[str, dict]:
    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "Bạn là AI đang được đánh giá. Trả lời chính xác, có giải thích."},
            {"role": "user", "content": question},
        ],
        "temperature": 0.2,
    }
    data = json.dumps(body).encode("utf-8")
    req = urllib_request.Request(
        ENDPOINT,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Cookie": cookie,
        },
        method="POST",
    )
    t0 = time.time()
    with urllib_request.urlopen(req, timeout=600) as resp:
        raw_text = resp.read().decode("utf-8")
    duration = time.time() - t0

    # SSE parse
    content_parts: list[str] = []
    usage = {}
    for line in raw_text.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        if line.startswith("data: "):
            line = line[6:]
        if line == "[DONE]":
            continue
        try:
            chunk = json.loads(line)
        except Exception:
            continue
        delta = chunk.get("choices", [{}])[0].get("delta", {})
        if "content" in delta:
            content_parts.append(delta["content"])
        if "usage" in chunk:
            usage = chunk["usage"]
    content = "".join(content_parts)
    return content, {"duration_s": round(duration, 3), "usage": usage}


def main() -> None:
    print(f"[INFO] Reading {TEST_FILE}")
    text = TEST_FILE.read_text(encoding="utf-8")
    parts = re.split(r"\n##\s+(\d+)\.\s*", text)
    # parts[0] = preamble, then pairs (num, body)
    questions: dict[str, str] = {}
    for i in range(1, len(parts), 2):
        num = parts[i].strip().zfill(2)
        body = parts[i + 1].strip() if i + 1 < len(parts) else ""
        # strip the next ## heading if present in the body
        m = re.match(r"(.*?)(?=\n##\s+\d+\.)", body, flags=re.S)
        q = (m.group(1) if m else body).strip()
        questions[f"T{num}"] = q

    print(f"[INFO] Found {len(questions)} questions: {sorted(questions.keys())}")

    cookie = get_cookie()
    print(f"[INFO] Got cookie: {cookie[:20]}...")

    skipped = 0
    for tid in sorted(questions):
        q_dir = QUESTIONS_DIR
        resp_path = q_dir / f"{tid}.txt"
        meta_path = q_dir / f"{tid}.meta.json"

        # skip if already done
        if resp_path.exists() and meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text())
                if meta.get("status") == "ok" and int(meta.get("chars", 0) or 0) > 100:
                    print(f"[SKIP] {tid} already done ({meta.get('chars')} chars)")
                    skipped += 1
                    continue
            except Exception:
                pass

        print(f"[RUN] {tid}...", flush=True)
        try:
            content, info = call_api(questions[tid], cookie)
        except Exception as e:
            print(f"[ERR] {tid}: {e}")
            content = ""
            info = {"duration_s": 0, "usage": {}}

        chars = len(content)
        status = "ok" if chars > 100 else "fail"
        resp_path.write_text(content, encoding="utf-8")
        meta = {
            "task": TASK,
            "alias": ALIAS,
            "model": MODEL,
            "duration_s": info.get("duration_s", 0),
            "usage": info.get("usage", {}),
            "status": status,
            "chars": chars,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[DONE] {tid}: {chars} chars, status={status}")
        sys.stdout.flush()

    print(f"\n== Summary ==")
    ok = 0
    for tid in sorted(questions):
        meta_path = QUESTIONS_DIR / f"{tid}.meta.json"
        try:
            m = json.loads(meta_path.read_text())
            c = m.get("chars", 0)
            s = m.get("status", "?")
            print(f"  {tid}: {c} chars [{s}]")
            if s == "ok":
                ok += 1
        except Exception:
            print(f"  {tid}: MISSING")
    print(f"Total ok (chars>100): {ok}/10")


if __name__ == "__main__":
    main()
