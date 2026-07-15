#!/usr/bin/env python3
"""Run benchmark for model G52 (cmc/zai-org/GLM-5.1) against test-suite-v3."""

import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
TEST_FILE = os.path.join(BASE, "test-suits-v3.md")
OUT_DIR = os.path.join(BASE, "responses-v3", "G52")
ENDPOINT = "http://127.0.0.1:20132/v1/chat/completions"
MODEL = "cmc/zai-org/GLM-5.1"
COOKIE_CMD = ["python3", "/root/.openclaw/workspace/scripts/_mint_cookie.py"]

HEADERS_BASE = {"Content-Type": "application/json"}

os.makedirs(OUT_DIR, exist_ok=True)

# ---------- 1. Read and split test-suite ----------
with open(TEST_FILE, "r", encoding="utf-8") as f:
    text = f.read()

parts = re.split(r"\n##\s+(\d+)\.", text)
questions = []
for i in range(1, len(parts), 2):
    num = int(parts[i].strip())
    q = parts[i + 1].strip() if i + 1 < len(parts) else ""
    questions.append((num, q))

if not questions:
    print("No questions found", file=sys.stderr)
    sys.exit(1)
print(f"Loaded {len(questions)} questions")

# ---------- 2. Cookie ----------
def get_cookie():
    r = subprocess.run(COOKIE_CMD, capture_output=True, text=True)
    cookie = r.stdout.strip()
    if not cookie:
        raise RuntimeError(f"Failed to get cookie: {r.stderr}")
    return cookie

# ---------- 3. Response parser (handles both SSE and single JSON) ----------
def parse_response(raw_text: str):
    """Extract content dict and usage from either a single JSON or SSE stream."""
    lines = raw_text.strip().split("\n")
    # If it looks like JSON, try single-shot parse first
    if len(lines) == 1 and lines[0].lstrip().startswith("{"):
        try:
            obj = json.loads(raw_text)
            c = obj.get("choices", [{}])[0]
            msg = c.get("message", {})
            content = msg.get("content", "")
            usage = obj.get("usage", {})
            if content:
                return content, usage
        except Exception:
            pass

    # Otherwise treat as SSE
    content_parts, usage = [], {}
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.startswith("data: "):
            line = line[6:]
        if line == "[DONE]":
            continue
        try:
            chunk = json.loads(line)
            delta = chunk.get("choices", [{}])[0].get("delta", {})
            if "content" in delta:
                content_parts.append(delta["content"])
            if "usage" in chunk:
                usage = chunk["usage"]
        except Exception:
            continue
    return "".join(content_parts), usage

# ---------- 4. Call API ----------
def call_question(label: str, question_text: str) -> dict:
    out_path = os.path.join(OUT_DIR, f"{label}.txt")
    meta_path = os.path.join(OUT_DIR, f"{label}.json")

    # Skip existing ok result with chars>100
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r") as mf:
                meta = json.load(mf)
            if meta.get("status") == "ok" and meta.get("chars", 0) > 100:
                print(f"[{label}] Skipping (already ok, {meta['chars']} chars)")
                return meta
        except Exception:
            pass

    cookie = get_cookie()
    headers = dict(HEADERS_BASE)
    headers["Cookie"] = cookie

    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "You are being evaluated. Answer accurately with reasoning."},
            {"role": "user", "content": question_text},
        ],
        "temperature": 0.2,
    }

    t0 = time.time()
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except Exception as e:
        duration_s = time.time() - t0
        meta = {
            "task": label, "alias": "G52", "model": MODEL,
            "duration_s": round(duration_s, 2), "usage": {},
            "status": "error", "chars": 0,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "error": str(e),
        }
        with open(meta_path, "w") as mf:
            json.dump(meta, mf, indent=2)
        print(f"[{label}] ERROR: {e}")
        return meta

    content, usage = parse_response(raw)
    duration_s = time.time() - t0
    chars = len(content)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)

    status = "ok" if chars > 100 else "short"
    meta = {
        "task": label, "alias": "G52", "model": MODEL,
        "duration_s": round(duration_s, 2), "usage": usage,
        "status": status, "chars": chars,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }
    with open(meta_path, "w") as mf:
        json.dump(meta, mf, indent=2)
    print(f"[{label}] {status} | {chars} chars | {duration_s:.1f}s")
    return meta


# ---------- 5. Main ----------
def main():
    results = {}
    for num, q in questions:
        label = f"T{num:02d}"
        results[label] = call_question(label, q)

    ok = sum(1 for r in results.values() if r.get("chars", 0) > 100)
    print(f"\n=== G52 Benchmark complete: {ok}/10 with chars>100 ===")

if __name__ == "__main__":
    main()
