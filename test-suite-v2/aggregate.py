#!/usr/bin/env python3
"""Aggregate blind judgments -> per-model scores."""
import json, pathlib, statistics

ROOT = pathlib.Path("/root/.openclaw/workspace/test-suite-v2")
mapping = json.loads((ROOT / "blind-mapping.json").read_text())

TASKS = [f"T{i:02d}" for i in range(1, 12)]
JUDGES = ["J1", "J2"]
JUDGE_NAME = {"J1": "gpt-5.4", "J2": "gpt-5.5"}
ALIASES = ["O7", "O8", "G4", "GF"]
MODEL_NAME = {
    "O7": "kr/claude-opus-4.7",
    "O8": "kr/claude-opus-4.8",
    "G4": "xai/grok-4",
    "GF": "xai/grok-4-fast-reasoning",
}
DIMS = ["correctness", "depth", "code_quality", "honesty", "follow_instructions"]

# raw[task][alias][judge] = {dim: score, note: ...}
raw = {t: {a: {} for a in ALIASES} for t in TASKS}
for t in TASKS:
    for j in JUDGES:
        path = ROOT / "judgments" / f"{t}-{j}.json"
        try:
            d = json.loads(path.read_text())
        except Exception as e:
            print(f"FAIL parse {path}: {e}")
            continue
        for label, alias in mapping[t].items():
            block = d.get(label, {})
            raw[t][alias][j] = {
                **{dim: block.get(dim, 0) for dim in DIMS},
                "note": block.get("note", "")
            }

# Compute per-task per-alias avg-of-judges total
results = {}
for a in ALIASES:
    per_task = {}
    sums = []
    for t in TASKS:
        # per-judge mean
        judge_means = []
        notes = []
        for j in JUDGES:
            if j not in raw[t][a]: continue
            scores = [raw[t][a][j].get(dim, 0) for dim in DIMS]
            judge_means.append(statistics.mean(scores))
            notes.append(f"[{JUDGE_NAME[j]}] " + raw[t][a][j].get("note", ""))
        if judge_means:
            mean = statistics.mean(judge_means)
        else:
            mean = 0
        per_task[t] = {
            "mean": round(mean, 2),
            "j1": round(judge_means[0], 2) if len(judge_means) > 0 else None,
            "j2": round(judge_means[1], 2) if len(judge_means) > 1 else None,
            "notes": notes,
        }
        sums.append(mean)
    results[a] = {
        "model": MODEL_NAME[a],
        "average": round(statistics.mean(sums), 2),
        "tasks": per_task,
    }

# Per-dimension breakdown
dim_breakdown = {a: {dim: [] for dim in DIMS} for a in ALIASES}
for a in ALIASES:
    for t in TASKS:
        for j in JUDGES:
            if j not in raw[t][a]: continue
            for dim in DIMS:
                dim_breakdown[a][dim].append(raw[t][a][j].get(dim, 0))
dim_avg = {
    a: {dim: round(statistics.mean(v), 2) if v else 0 for dim, v in d.items()}
    for a, d in dim_breakdown.items()
}

out = {
    "blind_mapping_revealed": mapping,
    "per_dimension_avg": dim_avg,
    "rubric": DIMS,
    "judges": JUDGE_NAME,
    "model_aliases": MODEL_NAME,
    "results": results,
}
(ROOT / "scores-final.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))

# Print summary table
print("\n=== OVERALL AVG (5-dim mean, 2 judges) ===")
ranked = sorted(results.items(), key=lambda x: -x[1]["average"])
for a, r in ranked:
    print(f"  {a} ({r['model']:32s}): {r['average']}")

print("\n=== PER-DIMENSION AVG ===")
hdr = "task".ljust(8) + "".join(d[:6].ljust(8) for d in DIMS)
print("model".ljust(35) + "".join(d[:6].ljust(8) for d in DIMS))
for a in ALIASES:
    row = MODEL_NAME[a].ljust(35)
    for dim in DIMS:
        row += str(dim_avg[a][dim]).ljust(8)
    print(row)

print("\n=== PER-TASK PER-MODEL ===")
header = "task".ljust(6) + "".join(a.ljust(8) for a in ALIASES)
print(header)
for t in TASKS:
    row = t.ljust(6)
    for a in ALIASES:
        row += str(results[a]["tasks"][t]["mean"]).ljust(8)
    print(row)
