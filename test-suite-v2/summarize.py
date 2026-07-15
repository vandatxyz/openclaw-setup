#!/usr/bin/env python3
import json, os
from datetime import datetime, timezone

DIR = "/root/.openclaw/workspace/test-suite-v2/responses-live-antigravity/nesv__claude-opus-4-6-antigravity"
MODEL = "nesv/claude-opus-4-6-antigravity"

total_chars = 0
total_duration = 0
success_count = 0
fail_count = 0
details = []

for task in sorted(["T%02d" % i for i in range(1, 12)]):
    meta_path = os.path.join(DIR, f"{task}.meta.json")
    
    if os.path.exists(meta_path):
        with open(meta_path) as f:
            meta = json.load(f)
    else:
        meta = {"status": "missing", "duration_s": 0, "content_length": 0, "usage": {}, "attempt": 0}
    
    status = meta.get("status", "unknown")
    dur = meta.get("duration_s", 0)
    clen = meta.get("content_length", 0)
    usage = meta.get("usage", {})
    attempt = meta.get("attempt", 0)
    
    if status == "success":
        success_count += 1
        total_chars += clen
        total_duration += dur
    else:
        fail_count += 1
    
    details.append({
        "task": task,
        "status": status,
        "chars": clen,
        "duration_s": dur,
        "tokens_prompt": usage.get("prompt_tokens", 0),
        "tokens_completion": usage.get("completion_tokens", 0),
        "tokens_total": usage.get("total_tokens", 0),
        "attempt": attempt
    })

avg_chars = total_chars / success_count if success_count > 0 else 0
avg_duration = total_duration / success_count if success_count > 0 else 0

now = datetime.now(timezone.utc).isoformat()

summary = f"""BENCHMARK SUMMARY
=================
Model: {MODEL}
Date: {now}
Endpoint: http://127.0.0.1:20132 (green 9router)

Results: {success_count}/11 success, {fail_count}/11 failed

Average response length: {avg_chars:.0f} chars
Average duration: {avg_duration:.1f}s

Per-task detail:
Task  Status       Chars     Duration(s)  Tokens(prompt/compl/total)  Attempt
"""

for d in details:
    summary += f"{d['task']}  {d['status']:<12} {d['chars']:>6}  {d['duration_s']:>10.1f}  {d['tokens_prompt']:>6}/{d['tokens_completion']:>5}/{d['tokens_total']:>5}     {d['attempt']}\n"

summary += "\nFailures:\n"

failure_found = False
for d in details:
    if d['status'] != 'success':
        summary += f"  {d['task']}: {d['status']}\n"
        failure_found = True

if not failure_found:
    summary += "  None\n"

summary += f"\nTotal: {success_count} success, {fail_count} failed"

with open(os.path.join(DIR, "SUMMARY.txt"), "w") as f:
    f.write(summary)

print(summary)
