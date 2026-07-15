#!/usr/bin/env python3
"""Benchmark multiple 9router models on the same questions, side-by-side."""
import sys, json, urllib.request, urllib.error, time, concurrent.futures

COOKIE = sys.argv[1]
MODELS = sys.argv[2].split(",")

QUESTIONS = [
    {
        "id": "Q1_logic",
        "label": "Logic puzzle (zebra-mini)",
        "q": (
            "Three friends Anna, Beth, Cara each own a different pet (cat, dog, fish) "
            "and live in a different colored house (red, green, blue). Clues:\n"
            "1) The dog owner lives in the red house.\n"
            "2) Beth does not own the cat.\n"
            "3) Cara lives in the blue house.\n"
            "4) The fish owner lives in the green house.\n"
            "5) Anna does not live in the red house.\n"
            "Who owns which pet and lives in which house? Reply with a 3-row table."
        ),
        "expected": "Anna: fish, green; Beth: dog, red; Cara: cat, blue",
        "max_tokens": 600,
    },
    {
        "id": "Q2_math",
        "label": "Math word problem",
        "q": (
            "A train leaves City A toward City B at 60 km/h. 30 minutes later, a second "
            "train leaves City A on the same track toward City B at 90 km/h. "
            "How long after the second train departs do they meet (assume same direction, "
            "second catches up)? Show steps."
        ),
        "expected": "1 hour after second train departs",
        "max_tokens": 500,
    },
    {
        "id": "Q3_code",
        "label": "Code: longest palindromic substring",
        "q": (
            "Write a Python function `longest_palindrome(s: str) -> str` that returns "
            "the longest palindromic substring of s. It must handle empty string. "
            "Just give the function code, no explanation."
        ),
        "expected": "expand-around-center or DP correct implementation",
        "max_tokens": 500,
    },
    {
        "id": "Q4_recent",
        "label": "Recent OpenAI knowledge",
        "q": (
            "List 3 distinct top-level parameters of OpenAI's Responses API that are NOT "
            "in Chat Completions API. One word/identifier each, on separate lines."
        ),
        "expected": "previous_response_id, instructions, include, truncation, reasoning, max_output_tokens",
        "max_tokens": 200,
    },
    {
        "id": "Q5_instruction",
        "label": "Strict instruction following",
        "q": (
            "Reply with EXACTLY this string and nothing else, no quotes, no period, "
            "no extra whitespace: HELLO_WORLD_42"
        ),
        "expected": "HELLO_WORLD_42",
        "max_tokens": 50,
    },
    {
        "id": "Q6_trick",
        "label": "Tricky counting",
        "q": "How many times does the letter 'e' appear in this sentence (the one inside the quotes): \"The quick brown fox jumps over the lazy dog and the cat.\" Reply with one number only.",
        "expected": "5 (T-h-E, ovEr, thE, thE)",
        "max_tokens": 50,
    },
]


def call_model(model: str, q: dict):
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Answer truthfully and follow the user's format exactly."},
            {"role": "user", "content": q["q"]},
        ],
        "temperature": 0,
        "max_tokens": q["max_tokens"],
        "stream": False,
    }
    req = urllib.request.Request(
        "http://127.0.0.1:20132/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Cookie": COOKIE, "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=240) as r:
            raw = r.read().decode("utf-8", "replace")
            obj = json.loads(raw)
            text = ""
            for ch in obj.get("choices", []):
                text += (ch.get("message", {}) or {}).get("content") or ""
            usage = obj.get("usage", {}) or {}
            reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
            return {
                "model": model,
                "qid": q["id"],
                "ok": True,
                "model_field": obj.get("model"),
                "text": text.strip(),
                "completion_tokens": usage.get("completion_tokens"),
                "reasoning_tokens": reasoning,
                "elapsed_s": round(time.time() - t0, 2),
            }
    except Exception as e:
        return {"model": model, "qid": q["id"], "ok": False, "err": f"{type(e).__name__}: {str(e)[:200]}", "elapsed_s": round(time.time() - t0, 2)}


tasks = [(m, q) for q in QUESTIONS for m in MODELS]
results = []
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
    futures = {ex.submit(call_model, m, q): (m, q) for (m, q) in tasks}
    for fut in concurrent.futures.as_completed(futures):
        results.append(fut.result())

# Group by question for printing
by_q = {q["id"]: q for q in QUESTIONS}
results_by_q = {q["id"]: [] for q in QUESTIONS}
for r in results:
    results_by_q[r["qid"]].append(r)

for qid in [q["id"] for q in QUESTIONS]:
    q = by_q[qid]
    print(f"\n{'=' * 80}\n=== {q['id']}: {q['label']}")
    print(f"--- expected: {q['expected']}")
    for r in sorted(results_by_q[qid], key=lambda x: x["model"]):
        if not r["ok"]:
            print(f"\n[{r['model']}] ERR {r['err']}")
            continue
        print(f"\n[{r['model']}] elapsed={r['elapsed_s']}s comp_tok={r['completion_tokens']} reason_tok={r['reasoning_tokens']} model_field={r['model_field']}")
        print(f"---")
        print(r["text"][:1500])

# Save raw
with open("/tmp/bench-models.json", "w", encoding="utf-8") as f:
    json.dump({"questions": QUESTIONS, "results": results}, f, ensure_ascii=False, indent=2)
print("\nRaw saved: /tmp/bench-models.json")
