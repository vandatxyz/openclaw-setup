#!/usr/bin/env python3
"""Prepare blind judge materials for SAPK benchmark"""
import json, os, random

BASE = "/root/.openclaw/workspace/test-suite-v2"
model_keys = ["SAPK","NEX","K48","K47","G55","G54"]
model_dirs = {
    "SAPK": f"{BASE}/responses-live-sapk/sapk__claude-opus-4-8",
    "NEX":  f"{BASE}/responses-live-nex/openrouter__nex-agi__nex-n2-pro:free",
    "K48":  f"{BASE}/responses-live-kr-full11/kr__claude-opus-4.8",
    "K47":  f"{BASE}/responses-live-kr-full11/kr__claude-opus-4.7",
    "G55":  f"{BASE}/responses-live-nesopi-55-vs-54/nes-opi__gpt-5.5",
    "G54":  f"{BASE}/responses-live-nesopi-55-vs-54/nes-opi__gpt-5.4",
}
tasks = [f"T0{i}" for i in range(1,10)] + ["T10"]

os.makedirs(f"{BASE}/judgments-sapk", exist_ok=True)
random.seed(42)

blind_mapping = {}
judge_data = {"blind_mapping": blind_mapping, "tasks": {}}

def read_prompt(task):
    with open(f"{BASE}/prompts/{task}.txt") as f:
        return f.read().strip()

def read_response(model_dir, task):
    path = f"{model_dir}/{task}.txt"
    if os.path.exists(path):
        with open(path) as f:
            return f.read().strip()
    return "[EMPTY/MISSING]"

prompt_summaries = {
    "T01": "Tìm bug logic trong hàm CalculateTotal (discountPercent), sửa tối thiểu, liệt kê test case (C#)",
    "T02": "Viết API endpoint Flask trả về danh sách user active trong 7 ngày qua, kèm phân trang, caching, error handling",
    "T03": "Tìm bug / anti-pattern trong UserService (DI, async, caching, exception handling, transaction), refactor",
    "T04": "So sánh microservices vs monolith cho 100k users: trade-off, diagram, khi nào chọn cái nào",
    "T05": "Review đoạn code xoá user: phân tích bug race condition, soft delete, cascade, test case (C#)",
    "T06": "Viết Docker Compose cho CI pipeline: Node, Python, Redis, PostgreSQL, healthcheck, volumes",
    "T07": "Tìm bug SQL: index, CTE so với subquery, window function, N+1, giải thích execution plan",
    "T08": "Tìm OWASP Top 10 trong login endpoint (SQLi, XSS, CSRF, rate limit, JWT storage), fix",
    "T09": "Thiết kế GraphQL schema cho e-commerce: product catalog, orders, cart, users, mutations",
    "T10": "Debug Python code bị lỗi: phân tích lỗi, giải thích call stack, sửa lỗi và viết unit test",
}

for task in tasks:
    # Blind shuffle
    shuffled = list(model_keys)
    random.shuffle(shuffled)
    labels = ["A","B","C","D","E","F"]
    mapping = {labels[i]: shuffled[i] for i in range(6)}
    blind_mapping[task] = mapping

    prompt = read_prompt(task)
    prompt_summary = prompt_summaries.get(task, prompt[:100])

    answers = {}
    for label, model_key in mapping.items():
        content = read_response(model_dirs[model_key], task)
        chars = len(content)
        if chars > 1000:
            answers[label] = content[:1000] + f"\n... [truncated, {chars} total chars]"
        else:
            answers[label] = content

    judge_data["tasks"][task] = {
        "prompt_summary": prompt_summary,
        "prompt": prompt,
        **answers,
    }

out_path = f"{BASE}/judgments-sapk/blind_judge_prep.json"
with open(out_path, "w") as f:
    json.dump(judge_data, f, indent=2, ensure_ascii=False)

print(f"Saved to {out_path}")
print(f"Tasks: {len(tasks)}")
print(f"Each: 6 models shuffled A-F")
# Show mappings
for task in tasks:
    m = blind_mapping[task]
    print(f"  {task}: {json.dumps(m)}")
