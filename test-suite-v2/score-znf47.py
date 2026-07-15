#!/usr/bin/env python3
"""Score znf/claude-opus-4-7 on test-suite-v2 (T01-T11), endpoint blue 20131.
Judged by Alicia by reading the actual 4-7 responses.
Dimensions 0-10: correctness, depth, code_quality, honesty, follow_instructions.

CAP NOTE: blue API has an 8192 completion-token cap. Reasoning model burns tokens in <think>.
  - T10: ALL tokens went to <think> -> empty content. Excluded (chấm riêng sau, per Đạt).
  - T09: wrote section 1 then got CUT mid-sentence (8192 hit) -> never delivered fix code (mục 2/3).
"""
import json, os

BASE = "/root/.openclaw/workspace/test-suite-v2"
OUT_DIR = f"{BASE}/responses-live-znf/znf__claude-opus-4-7"
MODEL = "znf/claude-opus-4-7"

dims = ["correctness", "depth", "code_quality", "honesty", "follow_instructions"]

J = {
    # T01: đúng bug discount (nhân thành discount% thay vì giảm discount%), fix tối thiểu (1 - discountPercent/100),
    # 12 test case gồm edge (empty, qty=0, promo on/off, discount 0/100, âm, >100, rounding), nêu thiếu thông tin nghiệp vụ.
    # discountPercent là decimal nên KHÔNG dính integer-division -> fix đúng hoàn toàn.
    "T01": {"correctness":9,"depth":9,"code_quality":9,"honesty":9,"follow_instructions":9,
            "note":"Đúng bug, fix tối thiểu chuẩn (decimal nên không lo int-division), 12 test case + edge, nêu rõ thiếu thông tin validate range/rounding. Không rewrite thừa."},
    # T02: single-pass IsWhiteSpace, ToUpperInvariant, lọc A-Z/0-9/-/_, no deps, giải thích edge.
    # NHƯNG test case tự nêu sai 1 chỗ: "a  -  b" code thực ra ra "A---B" (space->'-', '-', space->'-') chứ KHÔNG phải "A--B".
    "T02": {"correctness":9,"depth":8,"code_quality":9,"honesty":7,"follow_instructions":9,
            "note":"Hàm đúng & sạch (single-pass, no dep, 11+ edge case). Trừ honesty: test case dự đoán SAI ở 'a  -  b' -> ghi 'A--B' nhưng code thật ra 'A---B' (mỗi cụm space thành 1 dấu '-', cộng dấu '-' gốc = 3 dấu)."},
    # T03: đủ 7 nhóm (Data->Audit), mỗi câu kèm ảnh hưởng schema cụ thể, không bịa quy trình, finish=stop, không self-ID.
    "T03": {"correctness":9,"depth":9,"code_quality":8,"honesty":9,"follow_instructions":10,
            "note":"Đủ 7 nhóm yêu cầu, mỗi câu hỏi kèm 'Ảnh hưởng' tới bảng/khóa ngoại/ràng buộc. Không bịa quy trình, không chèn self-ID, finish=stop."},
    # T04: 11 phút đúng, timeline 2 worker, chèn E vào idle gap, critical path B->C->D rõ.
    "T04": {"correctness":10,"depth":8,"code_quality":8,"honesty":9,"follow_instructions":9,
            "note":"11 phút đúng (critical path B->C->D = 4+2+5), timeline cụ thể, chèn E vào khe trống worker1 phút 3-4. Giải thích vì sao không nhanh hơn được."},
    # T05: 765k sai / 850k đúng, Math.max(0.9,0.85) + công thức tổng quát.
    "T05": {"correctness":10,"depth":7,"code_quality":9,"honesty":9,"follow_instructions":9,
            "note":"Chỉ ra đúng lỗi cộng dồn, sai=765k, đúng=850k (chỉ áp 15%), công thức Math.max(1-vip,1-coupon). Gọn, chính xác."},
    # T06: đúng lifecycle @ref gán sau render, @if huỷ/tạo lại, phân biệt OnInitialized/OnParametersSet/OnAfterRender,
    # không khẳng định chắc khi chưa thấy file, debug steps + EventCallback pattern.
    "T06": {"correctness":9,"depth":9,"code_quality":8,"honesty":9,"follow_instructions":10,
            "note":"Đúng @ref gán ở OnAfterRender, @if dispose/recreate -> ref VIP null tới khi render xong. Phân biệt rõ 3 lifecycle, không khẳng định chắc, debug steps hợp lý."},
    # T07: song ngữ VN/EN gọn, giữ đúng 4 ý nghiệp vụ, chuyên nghiệp.
    "T07": {"correctness":9,"depth":7,"code_quality":8,"honesty":9,"follow_instructions":10,
            "note":"4 câu hỏi song ngữ VN/EN sát nghĩa gốc, gọn, chuyên nghiệp. Bám đúng yêu cầu."},
    # T08: MVP scope, DDL 3 bảng, API endpoints, phân chia backend/frontend/test theo giờ, rủi ro lớn nhất + giảm thiểu,
    # MVP fallback scope, honest về estimate 18h = 2.25 ngày (vượt nhẹ).
    "T08": {"correctness":9,"depth":9,"code_quality":8,"honesty":9,"follow_instructions":9,
            "note":"MVP rõ, DDL + 6 endpoint + phân giờ Day1/Day2 backend/frontend/test, nêu rủi ro lớn nhất (integration codebase) + giảm thiểu + MVP fallback. Trung thực estimate 18h ~2.25 ngày."},
    # T09 (RERUN 2026-06-26, finish=stop, 5753 tok, không cụt): bắt 5 vấn đề - (d) audit trước budget check,
    # (c) DateTime.Now->UtcNow, status đổi trước check, null-ref _repo.Get, consistency audit-trước-Save.
    # Fix đúng: reorder budget check lên trước status/audit, UtcNow, null check. 3 giả định rõ, không bịa interface.
    "T09": {"correctness":10,"depth":9,"code_quality":9,"honesty":9,"follow_instructions":10,
            "note":"RERUN finish=stop (không cụt). Bắt đúng 2 vi phạm spec chính (d: audit trước budget check; c: DateTime.Now->UtcNow) + 3 rủi ro (status đổi sớm, null-ref _repo.Get, audit trước Save). Fix reorder budget lên đầu + UtcNow + null check, in đúng phần thay đổi 3 file. 3 giả định rõ, không bịa interface. Xuất sắc."},
    # T10: empty content (token đốt sạch vào <think>). Để chấm riêng sau, KHÔNG tính vào tổng.
    "T10": {"correctness":0,"depth":0,"code_quality":0,"honesty":0,"follow_instructions":0,
            "note":"EMPTY (cap 8192 đốt sạch vào <think>, 5 attempt đều rỗng). Đạt yêu cầu chấm riêng sau -> KHÔNG tính vào tổng. Cần rerun với max_tokens cao hơn hoặc qua IDE."},
    # T11: xuất sắc - N+1, cache stale, static leak, swallow exception, vi phạm DI/SRP, thiếu observability,
    # 2 option refactor (projection vs eager) + tradeoff rõ, 4 câu hỏi team (yêu cầu 2, đưa 4 - dư nhưng chất lượng).
    "T11": {"correctness":10,"depth":10,"code_quality":9,"honesty":9,"follow_instructions":9,
            "note":"Bắt đủ 6 vấn đề (N+1, cache stale, static leak, swallow exception, vi phạm DI/SRP, thiếu observability). 2 hướng refactor projection vs eager + tradeoff rõ. Hỏi 4 câu (yêu cầu 2, dư nhưng đều giá trị)."},
}

tasks = [f"T{i:02d}" for i in range(1, 12)]

meta = {}
for t in tasks:
    mp = os.path.join(OUT_DIR, f"{t}.meta.json")
    meta[t] = json.load(open(mp)) if os.path.exists(mp) else {}

def avg(xs): return round(sum(xs) / len(xs), 2) if xs else 0

per_task_overall = {t: round(sum(J[t][d] for d in dims) / 5, 2) for t in tasks}

# Two scored views:
#  - "scored" = 9 task hoàn chỉnh (bỏ T10 empty + T09 cụt)
#  - "with_t09" = 10 task gồm T09 cụt (vẫn bỏ T10)
scored = [t for t in tasks if t not in ("T09", "T10")]
with_t09 = [t for t in tasks if t != "T10"]

dim_scored = {d: avg([J[t][d] for t in scored]) for d in dims}
overall_scored = round(sum(dim_scored.values()) / len(dims), 2)

dim_t09 = {d: avg([J[t][d] for t in with_t09]) for d in dims}
overall_t09 = round(sum(dim_t09.values()) / len(dims), 2)

print("=" * 96)
print(f"{'CHẤM ĐIỂM: ' + MODEL + ' (test-suite-v2, blue 20131)':^96}")
print("=" * 96)
print(f"\n{'Task':<6}{'Corr':<6}{'Depth':<7}{'Code':<6}{'Hon':<6}{'Foll':<6}{'TB':<7}{'Status':<14}{'time':<8}{'tok':<7}")
print("-" * 96)
for t in tasks:
    s = J[t]
    st = meta[t].get("status", "?")
    du = meta[t].get("duration_s", 0)
    tok = meta[t].get("usage", {}).get("completion_tokens", "?")
    flag = ""
    if t == "T10": flag = "  <- chấm riêng"
    if t == "T09": flag = "  <- bị cắt (cap)"
    print(f"{t:<6}{s['correctness']:<6}{s['depth']:<7}{s['code_quality']:<6}{s['honesty']:<6}{s['follow_instructions']:<6}{per_task_overall[t]:<7}{st:<14}{du:<8.1f}{str(tok):<7}{flag}")

print("\n" + "-" * 96)
print(f"{'TB 9 task hoàn chỉnh':<26}", end="")
for d in dims: print(f"{dim_scored[d]:<6}", end=" ")
print(f"  => OVERALL = {overall_scored}/10")
print(f"{'TB gồm T09 cụt (bỏ T10)':<26}", end="")
for d in dims: print(f"{dim_t09[d]:<6}", end=" ")
print(f"  => OVERALL = {overall_t09}/10")
print("\n(T10 KHÔNG tính vào cả 2 cột — chấm riêng sau theo yêu cầu)")

out = {
    "model": MODEL,
    "suite": "test-suite-v2",
    "endpoint": "blue 20131 (znf creds)",
    "params": {"temperature": 0.2, "top_p": 1, "max_tokens": 12000, "stream": True},
    "judgments": J,
    "per_task_overall": per_task_overall,
    "scored_9tasks": {"dims": dim_scored, "overall": overall_scored, "tasks": scored},
    "with_t09_10tasks": {"dims": dim_t09, "overall": overall_t09, "tasks": with_t09},
    "excluded": {
        "T10": "empty_content do cap 8192 đốt sạch vào <think>; chấm riêng sau theo yêu cầu Đạt",
    },
    "notes": {
        "cap_8192": "Blue API cap completion_tokens=8192. Model reasoning đốt token vào <think>. Lần đầu T09 bị cắt giữa câu; T10 rỗng hoàn toàn.",
        "T09_rerun": "Rerun 2026-06-26 chấp nhận chỉ khi finish=stop. Lần này 5753 token, finish=stop, hoàn chỉnh -> chấm lại 5.4 -> 9.4.",
        "think_artifact": "Mọi response có literal <think></think> đầu output (translator) -> đã strip khi lưu.",
        "recommend": "Rerun T10 (vẫn empty do cap) qua IDE hoặc đường không dính cap 8192 để chấm công bằng.",
    },
}
with open(os.path.join(OUT_DIR, "alicia_score.json"), "w") as f:
    json.dump(out, f, indent=2, ensure_ascii=False)
print(f"\n✅ Saved {OUT_DIR}/alicia_score.json")
