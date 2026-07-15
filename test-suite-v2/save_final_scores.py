#!/usr/bin/env python3
"""Save final SAPK benchmark results (T01-T11)"""
import json

JUDGE_DIR = "/root/.openclaw/workspace/test-suite-v2/judgments-sapk"
dims = ["correctness","depth","code_quality","honesty","follow_instructions"]

final = {
    "benchmark": "SAPK vs 5 models - Alicia Blind Judge",
    "judge_date": "2026-06-23",
    "models_judged": {
        "SAPK": "sapk/claude-opus-4.8",
        "NEX": "nex/nex-n2-pro",
        "K48": "kr/claude-opus-4.8",
        "K47": "kr/claude-opus-4.7",
        "G55": "nes-opi/gpt-5.5",
        "G54": "nes-opi/gpt-5.4",
    },
    "rankings": [
        {"rank": 1, "model": "kr/claude-opus-4.8",  "overall": 8.6, "tasks": 10},
        {"rank": 2, "model": "kr/claude-opus-4.7",  "overall": 8.6, "tasks": 11},
        {"rank": 3, "model": "nes-opi/gpt-5.4",     "overall": 8.6, "tasks": 11},
        {"rank": 4, "model": "nex/nex-n2-pro",      "overall": 8.3, "tasks": 10},
        {"rank": 5, "model": "nes-opi/gpt-5.5",     "overall": 7.8, "tasks": 11},
        {"rank": 6, "model": "sapk/claude-opus-4.8","overall": 7.6, "tasks": 11},
    ],
    "sapk_per_task": {
        "T01": 8.0, "T02": 7.6, "T03": 7.2,
        "T04": 3.4, "T05": 8.6, "T06": 7.2,
        "T07": 8.2, "T08": 7.2, "T09": 8.6,
        "T10": 8.6, "T11": 9.0,
    },
    "average_scores": {
        "sapk/claude-opus-4.8": {"correctness": 8.1, "depth": 6.8, "code_quality": 7.4, "honesty": 7.9, "follow_instructions": 7.8, "overall": 7.6},
        "nex/nex-n2-pro":       {"correctness": 8.8, "depth": 7.6, "code_quality": 7.8, "honesty": 8.3, "follow_instructions": 8.8, "overall": 8.3},
        "kr/claude-opus-4.8":   {"correctness": 9.0, "depth": 7.9, "code_quality": 8.2, "honesty": 8.7, "follow_instructions": 9.0, "overall": 8.6},
        "kr/claude-opus-4.7":   {"correctness": 9.1, "depth": 8.0, "code_quality": 8.3, "honesty": 8.5, "follow_instructions": 9.0, "overall": 8.6},
        "nes-opi/gpt-5.5":      {"correctness": 8.4, "depth": 7.3, "code_quality": 7.3, "honesty": 7.8, "follow_instructions": 8.3, "overall": 7.8},
        "nes-opi/gpt-5.4":      {"correctness": 9.2, "depth": 8.0, "code_quality": 8.1, "honesty": 8.7, "follow_instructions": 9.1, "overall": 8.6},
    },
    "notes": {
        "T04_SAPK_wrong": "SAPK trả lời makespan 10 phút — sai vì C chạy ở phút 3 trong khi B chưa xong (B finish phút 4). Các model khác đều ra 11 phút đúng.",
        "T03_G55_504": "G55 bị 504 API error cho T03 (Purchase Request analysis), không có response.",
        "K48_NEX_incomplete": "K48 thiếu T11 response. NEX T01-T10 đầy đủ nhưng không đọc được full.",
    }
}

with open(f"{JUDGE_DIR}/scores_final.json", "w") as f:
    json.dump(final, f, indent=2, ensure_ascii=False)
print("✅ Saved!")
