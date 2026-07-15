#!/usr/bin/env python3
"""Aggregate NX vs NP blind judgments -> per-model scores."""
import json, pathlib, statistics

ROOT = pathlib.Path("/root/.openclaw/workspace/test-suite-v2")
JDIR = ROOT / "judgments-nesopi"
mapping = json.loads((JDIR / "blind-mapping.json").read_text())

TASKS = [f"T{i:02d}" for i in range(1, 12)]
JUDGES = ["J1", "J2"]
JUDGE_NAME = {"J1": "gpt-5.4", "J2": "gpt-5.5"}
ALIASES = ["NX", "NP"]
MODEL_NAME = {
    "NX": "nes-opi/gpt-5.5",
    "NP": "nes-opi/gpt-5.5-pro20x",
}
DIMS = ["correctness", "depth", "code_quality", "honesty", "follow_instructions"]

raw = {t: {a: {} for a in ALIASES} for t in TASKS}
for t in TASKS:
    for j in JUDGES:
        path = JDIR / f"{t}-{j}.json"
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

results = {}
for a in ALIASES:
    per_task = {}
    for t in TASKS:
        judge_means = []
        notes = []
        for j in JUDGES:
            if j not in raw[t][a]:
                continue
            scores = [raw[t][a][j].get(dim, 0) for dim in DIMS]
            judge_means.append(statistics.mean(scores))
            notes.append(f"[{JUDGE_NAME[j]}] " + raw[t][a][j].get("note", ""))
        mean = statistics.mean(judge_means) if judge_means else 0
        per_task[t] = {
            "mean": round(mean, 2),
            "j1": round(judge_means[0], 2) if len(judge_means) > 0 else None,
            "j2": round(judge_means[1], 2) if len(judge_means) > 1 else None,
            "notes": notes,
        }
    overall = round(statistics.mean([per_task[t]["mean"] for t in TASKS]), 2)
    # per-dimension overall
    dim_means = {}
    for dim in DIMS:
        vals = []
        for t in TASKS:
            for j in JUDGES:
                if j in raw[t][a]:
                    vals.append(raw[t][a][j].get(dim, 0))
        dim_means[dim] = round(statistics.mean(vals), 2) if vals else 0
    results[a] = {
        "model": MODEL_NAME[a],
        "overall": overall,
        "per_dim": dim_means,
        "per_task": per_task,
    }

# Per-task winner
winners = {}
for t in TASKS:
    nx = results["NX"]["per_task"][t]["mean"]
    np = results["NP"]["per_task"][t]["mean"]
    if nx > np:
        w = "NX"
    elif np > nx:
        w = "NP"
    else:
        w = "TIE"
    winners[t] = {"NX": nx, "NP": np, "winner": w, "delta": round(abs(nx - np), 2)}

out = {
    "models": results,
    "per_task_winners": winners,
}
(JDIR / "scores-final.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
print(json.dumps(out, indent=2, ensure_ascii=False))
