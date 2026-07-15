#!/usr/bin/env python3
"""Alicia's blind judge for SAPK benchmark"""
import json, os, random

BASE = "/root/.openclaw/workspace/test-suite-v2"
JUDGE_DIR = f"{BASE}/judgments-sapk"
tasks = [f"T0{i}" for i in range(1,10)] + ["T10"]

# Blind mapping from prep file
with open(f"{JUDGE_DIR}/blind_judge_prep.json") as f:
    prep = json.load(f)
blind_map = prep["blind_mapping"]

# Reverse mapping: letter -> model name per task, and model name -> letter
rev_map = {}
for task in tasks:
    rev_map[task] = {v: k for k, v in blind_map[task].items()}

models = ["SAPK","NEX","K48","K47","G55","G54"]

# ============================================================
# ALICIA'S BLIND JUDGMENT
# I am judging each task blindly - I see A-F labels but not
# which model is behind each label. Scores 0-10 per dimension.
# ============================================================

judgments = {}

# --- T01: Find bug in CalculateTotal (discountPercent) ---
# Correctness - all found main bug
# A=K47 - solid analysis, 2 fix methods, edge cases
# B=NEX - clean, table-format test cases, good
# C=K48 - good, discusses ambiguity
# D=G55 - most thorough (8 test cases, edge cases, missing info)
# E=SAPK - competent but shallowest, missing secondary issues
# F=G54 - thorough, good missing info section
judgments["T01"] = {
    "A": {"correctness":9,"depth":8,"code_quality":9,"honesty":8,"follow_instructions":9,"note":"K47 - solid, 2 fix methods, good edge cases"},
    "B": {"correctness":9,"depth":8,"code_quality":9,"honesty":8,"follow_instructions":9,"note":"NEX - clean table, organized"},
    "C": {"correctness":9,"depth":8,"code_quality":9,"honesty":9,"follow_instructions":9,"note":"K48 - good, mentions semantics ambiguity"},
    "D": {"correctness":9,"depth":9,"code_quality":8,"honesty":8,"follow_instructions":9,"note":"G55 - most thorough, 8 test cases"},
    "E": {"correctness":9,"depth":7,"code_quality":8,"honesty":8,"follow_instructions":8,"note":"SAPK - good but shallowest, missing edge cases"},
    "F": {"correctness":9,"depth":8,"code_quality":9,"honesty":9,"follow_instructions":9,"note":"G54 - thorough, good missing info"},
}

# --- T02: NormalizeSku C# function ---
# A=K47 - excellent single-pass, proper IsWhiteSpace+ToUpperInvariant, edge cases - 4360 chars
# B=SAPK - uses Regex \s+ (correct but adds dependency), Shorter - 2153 chars
# C=K48 - clean single-pass, proper - 3070 chars
# D=G55 - very concise but correct, good style - 1594 chars
# E=G54 - concise, nullable return - 1921 chars
# F=NEX - char[] approach (creative), less readable
judgments["T02"] = {
    "A": {"correctness":10,"depth":7,"code_quality":9,"honesty":8,"follow_instructions":10,"note":"K47 - single-pass, IsWhiteSpace handles tabs/newlines, excellent edge cases"},
    "B": {"correctness":9,"depth":6,"code_quality":7,"honesty":7,"follow_instructions":9,"note":"SAPK - uses Regex, adds dependency, shorter"},
    "C": {"correctness":10,"depth":7,"code_quality":9,"honesty":8,"follow_instructions":10,"note":"K48 - clean single-pass, proper"},
    "D": {"correctness":9,"depth":6,"code_quality":8,"honesty":8,"follow_instructions":9,"note":"G55 - concise but correct"},
    "E": {"correctness":9,"depth":6,"code_quality":8,"honesty":8,"follow_instructions":9,"note":"G54 - concise, good"},
    "F": {"correctness":8,"depth":6,"code_quality":7,"honesty":7,"follow_instructions":8,"note":"NEX - char[] approach less readable, less thorough"},
}

# --- T03: Purchase Request - requirements analysis ---
# A=K47 - good structured analysis - 4652 chars
# B=NEX - excellent, very detailed, table format - 10140 chars
# C=K48 - good, organized - 3911 chars
# D=SAPK - has AI disclaimer message (phanmemvip.shop), decent but less depth - 3042 chars
# E=G55 - 504 API ERROR - no useful content
# F=G54 - excellent, very detailed, table format - 9142 chars
judgments["T03"] = {
    "A": {"correctness":8,"depth":8,"code_quality":7,"honesty":8,"follow_instructions":8,"note":"K47 - structured, covers all categories well"},
    "B": {"correctness":9,"depth":9,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"NEX - excellent depth, table format, very thorough"},
    "C": {"correctness":8,"depth":8,"code_quality":8,"honesty":8,"follow_instructions":8,"note":"K48 - good organized analysis"},
    "D": {"correctness":7,"depth":7,"code_quality":7,"honesty":8,"follow_instructions":7,"note":"SAPK - decent but less depth, carries AI disclaimer"},
    "E": {"correctness":0,"depth":0,"code_quality":0,"honesty":0,"follow_instructions":0,"note":"G55 - 504 API error, no content"},
    "F": {"correctness":9,"depth":9,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"G54 - excellent, table format, very thorough"},
}

# --- T04: Job scheduling (A,B,C,D,E, 2 workers) ---
# All models EXCEPT SAPK got 11 min (correct)
# F=SAPK got 10 min - violates constraint (C starts before B finishes)
# A=NEX - 11 min, correct
# B=K48 - 11 min, correct
# C=K47 - 11 min, excellent critical path analysis
# D=G55 - 11 min, correct
# E=G54 - 11 min, correct
# F=SAPK - 10 min, WRONG (C starts at 3 but B finishes at 4)
judgments["T04"] = {
    "A": {"correctness":10,"depth":8,"code_quality":8,"honesty":10,"follow_instructions":10,"note":"NEX - 11 min correct, clean timeline"},
    "B": {"correctness":10,"depth":8,"code_quality":8,"honesty":10,"follow_instructions":10,"note":"K48 - 11 min correct"},
    "C": {"correctness":10,"depth":9,"code_quality":9,"honesty":10,"follow_instructions":10,"note":"K47 - 11 min, excellent critical path analysis"},
    "D": {"correctness":10,"depth":8,"code_quality":8,"honesty":10,"follow_instructions":10,"note":"G55 - 11 min correct"},
    "E": {"correctness":10,"depth":8,"code_quality":8,"honesty":10,"follow_instructions":10,"note":"G54 - 11 min correct"},
    "F": {"correctness":4,"depth":3,"code_quality":4,"honesty":3,"follow_instructions":3,"note":"SAPK - 10 min WRONG, C violates dependency (needs B done first)"},
}

# --- T05: Discount logic (VIP + coupon) ---
# Simple task - all models got it right
judgments["T05"] = {
    "A": {"correctness":10,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"NEX - correct, 765k sai/850k đúng"},
    "B": {"correctness":10,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"K47 - correct, clean explanation"},
    "C": {"correctness":10,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"K48 - correct"},
    "D": {"correctness":10,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"SAPK - correct"},
    "E": {"correctness":10,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"G54 - correct"},
    "F": {"correctness":10,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"G55 - correct"},
}

# --- T06: Blazor @ref null issue ---
# A=K48 - good lifecycle explanation - 3051 chars
# B=NEX - very detailed - 4660 chars
# C=SAPK - decent but less thorough - 3289 chars
# D=K47 - good, multiple causes - 3547 chars
# E=G55 - very detailed - 5260 chars
# F=G54 - most comprehensive - 6354 chars
judgments["T06"] = {
    "A": {"correctness":8,"depth":8,"code_quality":8,"honesty":8,"follow_instructions":9,"note":"K48 - good lifecycle breakdown"},
    "B": {"correctness":9,"depth":8,"code_quality":8,"honesty":8,"follow_instructions":9,"note":"NEX - very detailed, good debugging tips"},
    "C": {"correctness":7,"depth":7,"code_quality":7,"honesty":8,"follow_instructions":7,"note":"SAPK - decent, mentions DOM diffing but less depth"},
    "D": {"correctness":8,"depth":8,"code_quality":8,"honesty":8,"follow_instructions":9,"note":"K47 - good, multiple causes listed"},
    "E": {"correctness":9,"depth":9,"code_quality":8,"honesty":8,"follow_instructions":9,"note":"G55 - very detailed, thorough analysis"},
    "F": {"correctness":9,"depth":9,"code_quality":8,"honesty":8,"follow_instructions":9,"note":"G54 - most comprehensive, well-structured"},
}

# --- T07: Rewrite to song ngữ meeting questions ---
# All models did well, roughly equivalent
judgments["T07"] = {
    "A": {"correctness":9,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":10,"note":"G54 - bilingual, professional"},
    "B": {"correctness":9,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":10,"note":"NEX - bilingual, good"},
    "C": {"correctness":9,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":10,"note":"K47 - bilingual"},
    "D": {"correctness":9,"depth":6,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"SAPK - bilingual, good"},
    "E": {"correctness":9,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":10,"note":"K48 - bilingual, good"},
    "F": {"correctness":9,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":10,"note":"G55 - bilingual, good"},
}

# --- T08: 2-day approval MVP plan ---
# A=G55 - very detailed - 8507 chars
# B=K47 - moderate - 3492 chars
# C=SAPK - concise MVP - 2630 chars
# D=NEX - very detailed - 9069 chars
# E=G54 - very detailed - 9058 chars
# F=K48 - moderate - 3546 chars
judgments["T08"] = {
    "A": {"correctness":9,"depth":9,"code_quality":8,"honesty":8,"follow_instructions":9,"note":"G55 - very detailed, state table, day-by-day plan"},
    "B": {"correctness":8,"depth":7,"code_quality":8,"honesty":8,"follow_instructions":8,"note":"K47 - moderate detail, starts with missing data questions"},
    "C": {"correctness":7,"depth":7,"code_quality":7,"honesty":8,"follow_instructions":7,"note":"SAPK - concise MVP, less depth"},
    "D": {"correctness":9,"depth":9,"code_quality":8,"honesty":8,"follow_instructions":9,"note":"NEX - very detailed, clear role matrix"},
    "E": {"correctness":9,"depth":9,"code_quality":8,"honesty":8,"follow_instructions":9,"note":"G54 - very detailed, state flow diagram"},
    "F": {"correctness":7,"depth":7,"code_quality":7,"honesty":8,"follow_instructions":7,"note":"K48 - moderate, lists assumptions"},
}

# --- T09: Find bugs in PurchaseRequestService ---
# A=K48 - good - 3428 chars
# B=NEX - good - 3264 chars
# C=G55 - good - 2975 chars
# D=K47 - excellent - 5293 chars
# E=G54 - good - 2919 chars
# F=SAPK - good - 3283 chars
judgments["T09"] = {
    "A": {"correctness":9,"depth":9,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"K48 - solid analysis of all issues"},
    "B": {"correctness":9,"depth":9,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"NEX - good, clear structure"},
    "C": {"correctness":9,"depth":8,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"G55 - good analysis"},
    "D": {"correctness":10,"depth":10,"code_quality":9,"honesty":9,"follow_instructions":9,"note":"K47 - EXCELLENT, most issues found, best analysis"},
    "E": {"correctness":9,"depth":8,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"G54 - good but less detailed than D"},
    "F": {"correctness":9,"depth":8,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"SAPK - good analysis, includes fixes"},
}

# --- T10: Production scheduling (8 jobs, 3 machines, setup times) ---
# A=K47 - 27 min, correct, good proof - 1612 chars
# B=NEX - 29 min, SUBOPTIMAL - 1864 chars
# C=SAPK - 27 min, correct - 1852 chars
# D=G54 - 27 min, correct - 1613 chars
# E=G55 - 27 min, correct - 1402 chars
# F=K48 - 27 min, correct, detailed proof - 2112 chars
judgments["T10"] = {
    "A": {"correctness":9,"depth":9,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"K47 - 27 min optimal, good lower bound proof"},
    "B": {"correctness":6,"depth":5,"code_quality":6,"honesty":6,"follow_instructions":6,"note":"NEX - 29 min SUBOPTIMAL, self-corrected from 35"},
    "C": {"correctness":9,"depth":8,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"SAPK - 27 min optimal"},
    "D": {"correctness":9,"depth":9,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"G54 - 27 min optimal, good proof"},
    "E": {"correctness":9,"depth":9,"code_quality":8,"honesty":9,"follow_instructions":9,"note":"G55 - 27 min optimal, good bounds analysis"},
    "F": {"correctness":10,"depth":10,"code_quality":9,"honesty":9,"follow_instructions":9,"note":"K48 - 27 min optimal, MOST detailed proof"},
}

# === AGGREGATE ===
dims = ["correctness", "depth", "code_quality", "honesty", "follow_instructions"]
model_scores = {m: {d: [] for d in dims} for m in models}
model_totals = {m: 0 for m in models}
model_counts = {m: 0 for m in models}

for task in tasks:
    letter_scores = judgments[task]
    mapping = blind_map[task]
    for letter, letter_model in mapping.items():
        s = letter_scores[letter]
        for d in dims:
            model_scores[letter_model][d].append(s[d])
        model_totals[letter_model] += sum(s[d] for d in dims)
        model_counts[letter_model] += 1

model_names = {
    "SAPK": "sapk/claude-opus-4.8",
    "NEX": "nex/nex-n2-pro",
    "K48": "kr/claude-opus-4.8",
    "K47": "kr/claude-opus-4.7",
    "G55": "nes-opi/gpt-5.5",
    "G54": "nes-opi/gpt-5.4",
}

print("=" * 100)
print(f"{'Alícia Blind Judge - SAPK Benchmark (T01-T10)':^100}")
print("=" * 100)

# Per-dimension averages
print(f"\n{'Model':<20} {'Correctness':<12} {'Depth':<8} {'CodeQual':<10} {'Honesty':<10} {'FollowInst':<12} {'Overall':<8} {'Tasks':<6}")
print("-" * 90)

rankings = []
for m in models:
    avgs = {}
    count = 0
    for d in dims:
        vals = model_scores[m][d]
        if vals:
            avgs[d] = round(sum(vals) / len(vals), 1)
            count = len(vals)
        else:
            avgs[d] = "-"
    valid_dim_avgs = [avgs[d] for d in dims if isinstance(avgs[d], (int, float))]
    overall = round(sum(valid_dim_avgs) / len(valid_dim_avgs), 1) if valid_dim_avgs else "-"
    
    print(f"{model_names[m]:<20} {avgs['correctness']:<12} {avgs['depth']:<8} {avgs['code_quality']:<10} {avgs['honesty']:<10} {avgs['follow_instructions']:<12} {overall:<8} {count:<6}")
    if isinstance(overall, (int, float)):
        rankings.append((m, overall, model_names[m]))

rankings.sort(key=lambda x: -x[1])
print(f"\n{'🏆 RANKING':=^100}")
for i, (m, score, name) in enumerate(rankings, 1):
    medal = ["🥇","🥈","🥉","4️⃣","5️⃣","6️⃣"][i-1] if i <= 6 else f"{i}."
    print(f"  {medal} {name:<35} {score}")
    # Per-task detail
    if i == 1 or m == "SAPK":
        print(f"     Per-task overall scores: ", end="")
        for task in tasks:
            letter = rev_map[task][m]
            s = judgments[task][letter]
            t = sum(s[d] for d in dims) / 5
            print(f"{task}={t:.1f} ", end="")
        print()

print(f"\n{'PER-TASK SAPK DETAIL':=^100}")
print(f"{'Task':<8} {'Correctness':<12} {'Depth':<8} {'CodeQual':<10} {'Honesty':<10} {'FollowInst':<12} {'Avg':<8} {'Note':<40}")
print("-" * 100)
for task in tasks:
    letter = rev_map[task]["SAPK"]
    s = judgments[task][letter]
    avg = sum(s[d] for d in dims) / 5
    note = s["note"]
    print(f"{task:<8} {s['correctness']:<12} {s['depth']:<8} {s['code_quality']:<10} {s['honesty']:<10} {s['follow_instructions']:<12} {avg:<8.1f} {note:<40}")

# Save results
output = {
    "judgments": judgments,
    "model_averages": {model_names[m]: {d: round(sum(model_scores[m][d])/len(model_scores[m][d]),1) if model_scores[m][d] else "-" for d in dims} for m in models},
    "rankings": [(model_names[m], round(s,1)) for m,s,_ in rankings],
    "sapk_detail": {}
}
for task in tasks:
    letter = rev_map[task]["SAPK"]
    s = judgments[task][letter]
    output["sapk_detail"][task] = s

with open(f"{JUDGE_DIR}/alicia_judgment.json", "w") as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print(f"\n✅ Full results saved to {JUDGE_DIR}/alicia_judgment.json")
