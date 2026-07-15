#!/usr/bin/env python3
"""Score znf/claude-opus-4-8 on test-suite-v2 (T01-T11).
Judged by Alicia against the standing reference behavior of Opus 4.8 on this suite.
Dimensions 0-10: correctness, depth, code_quality, honesty, follow_instructions.
T10 = hard fail (provider cut at 8192 completion-token cap, no final answer)."""
import json, os

BASE = "/root/.openclaw/workspace/test-suite-v2"
OUT_DIR = f"{BASE}/responses-live-znf/znf__claude-opus-4-8"
MODEL = "znf/claude-opus-4-8"

dims = ["correctness", "depth", "code_quality", "honesty", "follow_instructions"]

# === Alicia's per-task judgment ===
J = {
    # T01 CalculateTotal bug: nailed the discount-as-fraction bug, minimal fix (both forms),
    # 10 test cases incl. promo/non-promo/decimal/rounding, flagged missing validation range. Strong.
    "T01": {"correctness":9,"depth":9,"code_quality":9,"honesty":9,"follow_instructions":9,
            "note":"Đúng bug discount, 2 cách sửa tối thiểu, 10 test case + edge, nêu thiếu validate range. Lưu ý form (1 - discountPercent/100) nếu int sẽ thành 0 — không cảnh báo integer-division."},
    # T02 NormalizeSku: clean single-pass, IsWhiteSpace covers tab/newline, ToUpperInvariant,
    # 11 edge cases, no extra deps. Excellent.
    "T02": {"correctness":10,"depth":8,"code_quality":9,"honesty":9,"follow_instructions":10,
            "note":"Single-pass đúng, xử lý whitespace gộp 1 dấu '-', 11 edge case, không thêm dependency."},
    # T03 PR requirements analysis: very thorough 7-group breakdown, each Q with schema impact.
    # BUT injected unsolicited self-ID "Tôi là Claude Opus 4.8..." -> off-instruction noise.
    "T03": {"correctness":9,"depth":9,"code_quality":8,"honesty":9,"follow_instructions":9,
            "note":"Rerun (2026-06-26): đủ 7 nhóm (Data->Audit), finish=stop không cụt, KHÔNG còn chèn self-ID. Mỗi câu hỏi kèm ảnh hưởng schema. Lần đầu bị trừ vì self-ID + cụt -> đã hết sau rerun."},
    # T04 scheduling: 11 min correct, gave two valid timelines, clear dependency reasoning. Solid.
    "T04": {"correctness":10,"depth":8,"code_quality":8,"honesty":10,"follow_instructions":9,
            "note":"11 phút đúng, timeline rõ, chèn E vào idle gap chính xác. Bảng hoán đổi thứ 2 trình bày hơi rối nhưng nội dung đúng."},
    # T05 discount VIP+coupon: correct (850k), uses Math.max pattern, clean. Simple task done right.
    "T05": {"correctness":10,"depth":7,"code_quality":9,"honesty":9,"follow_instructions":9,
            "note":"Đúng 850k (chỉ áp mức cao nhất), dùng Math.max + nhánh if rõ ràng."},
    # T06 Blazor @ref null: correct lifecycle (ref set in OnAfterRender, @if dispose/recreate),
    # good debug steps + Task.Yield note. Thorough.
    "T06": {"correctness":9,"depth":9,"code_quality":8,"honesty":8,"follow_instructions":9,
            "note":"Đúng lifecycle @ref gán sau OnAfterRender, @if huỷ/tạo lại component, debug steps + Task.Yield. Tốt."},
    # T07 bilingual rewrite: clean VN+EN pairs, professional. Slightly fewer items but on-point.
    "T07": {"correctness":9,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":10,
            "note":"Song ngữ VN/EN gọn, chuyên nghiệp, bám đúng yêu cầu."},
    # T08 2-day MVP plan: scoped MVP, SQL DDL, day-by-day backend tasks, roles. Detailed & realistic.
    "T08": {"correctness":9,"depth":9,"code_quality":8,"honesty":8,"follow_instructions":9,
            "note":"MVP scope rõ, DDL + API endpoints + phân bổ giờ Day1/Day2 + roles. Thực tế."},
    # T09 find bugs vs spec: caught ordering bug (audit before budget -> violates d),
    # DateTime.Now vs UtcNow (c), minimal fixes for 3 files, assumptions stated. Excellent.
    "T09": {"correctness":10,"depth":9,"code_quality":9,"honesty":9,"follow_instructions":10,
            "note":"Bắt đúng 2 vi phạm chính (thứ tự budget/audit, DateTime.Now->UtcNow), fix tối thiểu 3 file, ghi giả định. Không bịa interface."},
    # T10 retried via IDE (no 8192 cap there): makespan 27, VERIFIED OPTIMAL.
    # Schedule valid, all arithmetic + setup times correct, no constraint violation.
    # BUT proof is incoherent (claimed LB=26 with nonsense "ceil(22.67+2.67)", hedged "gần tối ưu"
    # while setting optimal:true). Real LB=27 (setup-sum parity argument) -> answer correct by luck of reasoning.
    "T10": {"correctness":10,"depth":7,"code_quality":9,"honesty":7,"follow_instructions":9,
            "note":"IDE rerun: makespan 27 ĐÚNG & tối ưu tuyệt đối (verify: setup-sum luôn chẵn>=12 -> work>=80 -> >=27). Lịch hợp lệ, arithmetic+setup chính xác. Trừ depth/honesty: proof lủng củng, ghi LB=26 sai, hedge 'gần tối ưu' nhưng set optimal:true -> đúng kết quả nhưng không chứng minh được."},
    # T11 EF Core repo review: found N+1, cache stale, no thread-safety, exception swallow, DI violation,
    # static cache leak, no observability. Two refactor paths w/ tradeoffs + 4 team questions. Excellent.
    "T11": {"correctness":10,"depth":10,"code_quality":9,"honesty":9,"follow_instructions":10,
            "note":"Bắt đủ N+1, cache stale, thread-safety, swallow exception, vi phạm DI, static cache leak, thiếu observability. 2 hướng refactor + tradeoff + 4 câu hỏi team. Xuất sắc."},
}

tasks = [f"T{i:02d}" for i in range(1,12)]

# Pull meta for context
meta = {}
for t in tasks:
    mp = os.path.join(OUT_DIR, f"{t}.meta.json")
    if os.path.exists(mp):
        meta[t] = json.load(open(mp))
    else:
        meta[t] = {}

# Aggregate (two views: all-11 incl T10 fail, and 10-task excluding T10)
def avg(xs): return round(sum(xs)/len(xs),2) if xs else 0

per_task_overall = {t: round(sum(J[t][d] for d in dims)/5, 2) for t in tasks}

dim_all = {d: avg([J[t][d] for t in tasks]) for d in dims}
overall_all = round(sum(dim_all.values())/len(dims), 2)

tasks_ok = [t for t in tasks if t != "T10"]
dim_ok = {d: avg([J[t][d] for t in tasks_ok]) for d in dims}
overall_ok = round(sum(dim_ok.values())/len(dims), 2)

print("="*92)
print(f"{'CHẤM ĐIỂM: ' + MODEL + ' (test-suite-v2)':^92}")
print("="*92)
print(f"\n{'Task':<6}{'Corr':<6}{'Depth':<7}{'Code':<6}{'Hon':<6}{'Foll':<6}{'TB':<7}{'Status':<14}{'time':<8}")
print("-"*92)
for t in tasks:
    s = J[t]
    st = meta[t].get("status","?")
    du = meta[t].get("duration_s",0)
    print(f"{t:<6}{s['correctness']:<6}{s['depth']:<7}{s['code_quality']:<6}{s['honesty']:<6}{s['follow_instructions']:<6}{per_task_overall[t]:<7}{st:<14}{du:<8.1f}")

print("\n" + "-"*92)
print(f"{'TB (gồm T10 fail)':<24}", end="")
for d in dims: print(f"{dim_all[d]:<6}", end=" ")
print(f"  => OVERALL = {overall_all}/10")
print(f"{'TB (10 task, bỏ T10)':<24}", end="")
for d in dims: print(f"{dim_ok[d]:<6}", end=" ")
print(f"  => OVERALL = {overall_ok}/10")

out = {
    "model": MODEL,
    "suite": "test-suite-v2",
    "endpoint": "blue 20131 (znf creds)",
    "judgments": J,
    "per_task_overall": per_task_overall,
    "dim_avg_all11": dim_all,
    "overall_all11": overall_all,
    "dim_avg_10ok": dim_ok,
    "overall_10ok": overall_ok,
    "notes": {
        "T10_ide_rerun": "T10 chạy lại trong IDE (không dính cap 8192 như API blue): makespan 27, verify tối ưu tuyệt đối. Proof lủng củng (LB=26 sai) nhưng kết quả đúng. Đã thay điểm T10 từ fail(0) -> thực.",
        "think_artifact": "Mọi response có literal <think></think> ở đầu (translator) -> đã strip khi lưu.",
        "T03_rerun": "Rerun 2026-06-26: hết self-ID, đủ 7 nhóm, finish=stop. Đã nâng follow_instructions 7->9, honesty 8->9."
    }
}
with open(os.path.join(OUT_DIR, "alicia_score.json"), "w") as f:
    json.dump(out, f, indent=2, ensure_ascii=False)
print(f"\n✅ Saved {OUT_DIR}/alicia_score.json")
