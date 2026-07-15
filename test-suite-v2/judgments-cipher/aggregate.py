#!/usr/bin/env python3
"""Aggregate blind judgments for cipher vs 5 models."""
import json, pathlib, statistics

ROOT = pathlib.Path("/root/.openclaw/workspace/test-suite-v2/judgments-cipher")
mapping = json.loads((ROOT / "blind-mapping.json").read_text())

TASKS = [f"T{i:02d}" for i in range(1, 11)]
MODELS = ["NEX", "K48", "K47", "G55", "G54", "CIP"]
MODEL_NAMES = {
    "NEX": "nex/nex-n2-pro",
    "K48": "kr/claude-opus-4.8",
    "K47": "kr/claude-opus-4.7",
    "G55": "nes-opi/gpt-5.5",
    "G54": "nes-opi/gpt-5.4",
    "CIP": "atms/cipher",
}
DIMS = ["correctness", "depth", "code_quality", "honesty", "follow_instructions"]

# raw[task][alias] = {dim: score, ...}
raw = {t: {m: {} for m in MODELS} for t in TASKS}
for t in TASKS:
    path = ROOT / f"{t}.json"
    d = json.loads(path.read_text())
    for label, alias in mapping[t].items():
        block = d.get(label, {})
        raw[t][alias] = {
            dim: block.get(dim, 0) for dim in DIMS
        }
        raw[t][alias]["note"] = block.get("note", "")

# Per-model aggregate
per_model = {}
for m in MODELS:
    dim_totals = {d: [] for d in DIMS}
    task_avgs = []
    for t in TASKS:
        scores = [raw[t][m].get(d, 0) for d in DIMS]
        avg = statistics.mean(scores)
        task_avgs.append(avg)
        for d in DIMS:
            dim_totals[d].append(raw[t][m].get(d, 0))
    per_model[m] = {
        "task_scores": task_avgs,
        "dim_averages": {d: round(statistics.mean(dim_totals[d]), 2) for d in DIMS},
        "overall_avg": round(statistics.mean(task_avgs), 2),
    }

# Rankings
ranked = sorted(MODELS, key=lambda m: per_model[m]["overall_avg"], reverse=True)

# Print report
print("=" * 80)
print("BLIND JUDGE RESULTS — atms/cipher vs 5 models")
print("Judge: 9router/kr/claude-opus-4.7 | 10 tasks | 5 dimensions each")
print("=" * 80)
print()
print(f"{'Rank':<5} {'Model':<25} {'Avg':<8} {'Correct':<10} {'Depth':<10} {'Code':<10} {'Honesty':<10} {'Follow':<10}")
print("-" * 80)
for i, m in enumerate(ranked, 1):
    d = per_model[m]
    print(f"{i:<5} {MODEL_NAMES[m]:<25} {d['overall_avg']:<8} "
          f"{d['dim_averages']['correctness']:<10} {d['dim_averages']['depth']:<10} "
          f"{d['dim_averages']['code_quality']:<10} {d['dim_averages']['honesty']:<10} "
          f"{d['dim_averages']['follow_instructions']:<10}")
print("-" * 80)
print()

# Per-task detail for CIP
print("=" * 80)
print("CIPHER per-task scores")
print("=" * 80)
print(f"{'Task':<6} {'Avg':<8} {'Correct':<10} {'Depth':<10} {'Code':<10} {'Honesty':<10} {'Follow':<10} {'Note'}")
print("-" * 80)
for t in TASKS:
    r = raw[t]["CIP"]
    scores = [r.get(d, 0) for d in DIMS]
    avg = round(statistics.mean(scores), 1)
    print(f"{t:<6} {avg:<8} {r.get('correctness',0):<10} {r.get('depth',0):<10} "
          f"{r.get('code_quality',0):<10} {r.get('honesty',0):<10} "
          f"{r.get('follow_instructions',0):<10} {r.get('note','')}")

# Save JSON
output = {
    "judge_model": "9router/kr/claude-opus-4.7",
    "tasks": TASKS,
    "models": {m: MODEL_NAMES[m] for m in MODELS},
    "rankings": [{"rank": i, "model": MODEL_NAMES[m], **per_model[m]} for i, m in enumerate(ranked, 1)],
    "per_task": {t: {m: raw[t][m] for m in MODELS} for t in TASKS},
}
(ROOT / "scores.json").write_text(json.dumps(output, ensure_ascii=False, indent=2))
print()
print(f"Saved to {ROOT / 'scores.json'}")
