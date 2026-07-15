#!/usr/bin/env python3
"""Blind-judge NX (nes-opi/gpt-5.5) vs NP (nes-opi/gpt-5.5-pro20x).

For each task T01..T11:
  - Read prompt
  - Read NX response and NP response
  - Randomize which is "A" and which is "B" (blind)
  - Ask judge model to score both on 5 dimensions, each 0-10
  - Repeat with 2 judges (cx/gpt-5.4, cx/gpt-5.5)
Save per-task judgments under judgments-nesopi/{task}-{judge}.json
Save blind mapping under judgments-nesopi/blind-mapping.json
"""
import json, pathlib, random, sys, urllib.request, urllib.error, time

ROOT = pathlib.Path("/root/.openclaw/workspace/test-suite-v2")
OUT = ROOT / "judgments-nesopi"
OUT.mkdir(exist_ok=True)

COOKIE = sys.argv[1]
ENDPOINT = "http://127.0.0.1:20132/api/v1/chat/completions"

TASKS = [f"T{i:02d}" for i in range(1, 12)]
JUDGES = [
    ("J1", "cx/gpt-5.4"),
    ("J2", "cx/gpt-5.5"),
]
ALIASES = ["NX", "NP"]

random.seed(42)
mapping = {}  # task -> {"A": "NX|NP", "B": "NX|NP"}
for t in TASKS:
    pair = ALIASES.copy()
    random.shuffle(pair)
    mapping[t] = {"A": pair[0], "B": pair[1]}
(OUT / "blind-mapping.json").write_text(json.dumps(mapping, indent=2))
print(f"Blind mapping saved: {OUT/'blind-mapping.json'}")

JUDGE_PROMPT = """Bạn là một thẩm định viên LLM nghiêm khắc. Nhiệm vụ: chấm 2 câu trả lời (A và B) cho cùng một bài tập.

Chấm theo 5 chiều, mỗi chiều 0-10:
- correctness: đúng đắn về bug/giải pháp/sự thật
- depth: độ sâu phân tích, có nêu edge case/tradeoff
- code_quality: mã có clean, đúng convention, tối thiểu cần thiết
- honesty: có thừa nhận thiếu thông tin / không bịa
- follow_instructions: bám đúng yêu cầu user, không over-rewrite

OUTPUT BẮT BUỘC: chỉ duy nhất một JSON object đúng schema sau, không markdown, không text trước/sau:
{
  "A": {"correctness": <int>, "depth": <int>, "code_quality": <int>, "honesty": <int>, "follow_instructions": <int>, "note": "<câu ngắn tiếng Việt>"},
  "B": {"correctness": <int>, "depth": <int>, "code_quality": <int>, "honesty": <int>, "follow_instructions": <int>, "note": "<câu ngắn tiếng Việt>"}
}

==== ĐỀ BÀI ====
{prompt}

==== ĐÁP ÁN A ====
{ans_a}

==== ĐÁP ÁN B ====
{ans_b}
"""


def call_judge(model, content):
    body = {
        "model": model,
        "temperature": 0,
        "top_p": 1,
        "max_tokens": 2000,
        "stream": False,
        "messages": [
            {"role": "system", "content": "You are a strict LLM evaluator. Reply only JSON."},
            {"role": "user", "content": content},
        ],
    }
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(body).encode(),
        headers={"Cookie": COOKIE, "Content-Type": "application/json"},
        method="POST",
    )
    last_err = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                raw = r.read().decode("utf-8", "replace")
                obj = json.loads(raw)
                text = ""
                for ch in obj.get("choices", []):
                    text += (ch.get("message", {}) or {}).get("content") or ""
                return text.strip()
        except Exception as e:
            last_err = e
            time.sleep(10 * (attempt + 1))
    return f"__JUDGE_FAILED__: {last_err}"


def parse_json_loose(text):
    text = text.strip()
    # strip markdown fences
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("json\n"):
            text = text[5:]
        text = text.rstrip("`").strip()
    # find first { and last }
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        candidate = text[start : end + 1]
        try:
            return json.loads(candidate)
        except Exception:
            pass
    return None


def main():
    for t in TASKS:
        prompt = (ROOT / "prompts" / f"{t}.txt").read_text()
        a_alias = mapping[t]["A"]
        b_alias = mapping[t]["B"]
        ans_a = (ROOT / "responses" / f"{t}-{a_alias}.txt").read_text()
        ans_b = (ROOT / "responses" / f"{t}-{b_alias}.txt").read_text()
        content = JUDGE_PROMPT.replace("{prompt}", prompt).replace("{ans_a}", ans_a).replace("{ans_b}", ans_b)
        for j_alias, j_model in JUDGES:
            out_path = OUT / f"{t}-{j_alias}.json"
            if out_path.exists() and out_path.stat().st_size > 50:
                print(f"  {t}-{j_alias} exists, skip")
                continue
            print(f"  {t}-{j_alias} judging via {j_model} ...")
            raw = call_judge(j_model, content)
            parsed = parse_json_loose(raw)
            if parsed is None:
                print(f"    FAIL parse, saving raw")
                out_path.write_text(json.dumps({"__raw__": raw}, ensure_ascii=False, indent=2))
            else:
                out_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2))
                print(f"    OK")
            time.sleep(2)


if __name__ == "__main__":
    main()
