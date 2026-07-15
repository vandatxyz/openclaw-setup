# SCORING — zonen/claude-opus-4-8 (test-suite-v2, green endpoint)

Ngày chấm: 2026-06-25 (GMT+7)
Người chấm: subagent (Alicia)
Lưu ý: content có tag `<think></think>` ở đầu — đã bỏ q, chấm trên phần trả lời thực.

## Bảng từng task

| Task | Status | Điểm/10 | Nhận xét 1 dòng |
|------|--------|---------|-----------------|
| T01 | ok | 9 | Bắt đúng bug (nhân discountPercent/100 thay vì 1−discountPercent/100), fix tối thiểu chuẩn, 8 test case hợp lý. |
| T02 | ok (attempt 2) | 9 | NormalizeSku đúng spec, edge case đầy đủ kể cả "a @ b"→"A--B"; chỉ thiếu lưu ý ToUpperInvariant (Turkish-I). |
| T03 | ok | 9 | Phân loại 7 nhóm câu hỏi đúng yêu cầu, mỗi câu nêu rõ ảnh hưởng thiết kế DB, không bịa quy trình. |
| T04 | ok | 10 | Makespan 11 phút chính xác (critical path B→C→D=4+2+5), timeline đúng, E xếp vào khe rảnh hợp lệ. |
| T05 | ok | 10 | Chỉ ra cộng dồn sai, kết quả sai 765.000đ và đúng 850.000đ, công thức max() chuẩn. |
| T06 | ok | 9 | Giải thích @ref gán sau first render/OnAfterRender đúng, phân biệt lifecycle, đề xuất @key, trung thực không khẳng định khi chưa thấy .razor. |
| T07 | ok | 9 | Viết lại song ngữ Việt–Anh gọn, chuyên nghiệp, giữ đúng 4 ý nghiệp vụ. |
| T08 | ok | 8 | Plan 2 ngày MVP rõ task BE/FE/Test/DB, rủi ro approval-hierarchy hợp lý; trừ điểm vì tự giả định stack Node/React+Postgres trong khi các task khác là C#. |
| T09 | ok | 9 | Bắt đúng vi phạm (a/d audit ghi trước check budget) và (c DateTime.Now→UtcNow), fix reorder budget→save→audit; rủi ro atomicity được ghi nhận trung thực. |
| T10 | empty_content (FAIL) | 0 | Không có câu trả lời — chỉ sinh `<think></think>` rỗng qua mọi lần thử; không chấm được. |
| T11 | ok | 9 | Liệt kê 9 vấn đề đúng phân loại (N+1, static cache vô hạn, thiếu invalidation, nuốt exception, null, SRP, DI, async, observability), refactor projection + nêu tradeoff, 2 câu hỏi hợp lý. |

## Tổng hợp số liệu

- Số task ok: **10/11** (T10 fail).
- Tổng thời gian (SUMMARY.txt gốc, lần chạy đầu): **658.5s** (~11 phút) cho 11 task attempt 1.
  - + thời gian retry thủ công T02 (~195s, recover ở attempt 2) và T10 (2 vòng retry, mỗi vòng ~3 lần ×~124s, không cứu được).
- Tổng chars (SUMMARY.txt gốc): **23.709 chars**. Sau khi recover T02 (1.767 chars thay cho 16): **~25.444 chars** với T10 = 0.

## Điểm trung bình

- Tính trên cả 11 task (T10 = 0): **(9+9+9+10+10+9+9+8+9+0+9)/11 = 91/11 ≈ 8.27/10**
- Tính trên 10 task ok (loại T10): **91/10 = 9.1/10**

## Task fail không cứu được

- **T10** (lịch sản xuất 8 job / 3 máy với setup time theo cặp): status `empty_content`.
  - Lần chạy chính: 16 chars (`<think></think>` rỗng) — script gốc lầm tưởng "ok".
  - Retry vòng 1 (max_tokens 8000): 3/3 attempt đều think-only, real answer = 0 char.
  - Retry vòng 2 (nâng max_tokens lên 20000 để loại trừ cụt token reasoning): vẫn 3/3 attempt think-only, mỗi attempt ~124s.
  - **Lý do**: KHÔNG phải 429/quota (HTTP 200 mọi lần). Model "suy nghĩ" rất lâu rồi trả về nội dung rỗng trên đúng bài khó nhất (tối ưu makespan có setup time theo cặp). Nhiều khả năng model loop trong reasoning và không phát ra final answer. Đây là lỗi năng lực/độ ổn định thực sự của model trên task này, không cứu được bằng retry.

## Ghi chú kỹ thuật

- T02 ban đầu cũng bị "think-only rỗng" (16 chars) nhưng script gốc đánh dấu `ok` sai. Đã retry và recover thành công ở attempt 2 (1.767 chars, câu trả lời thực 1.752 chars).
- Bug của script `run-zonen-bench.sh`: điều kiện `[ -n "$PARSED_CONTENT" ]` coi `<think></think> ` (16 ký tự) là content hợp lệ → cần kiểm tra độ dài phần sau khi strip `<think>` tag. Script retry tạm (`/tmp/retry-zonen.sh`) đã sửa điểm này.
