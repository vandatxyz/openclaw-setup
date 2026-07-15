# PROMPT ĐÁNH GIÁ NĂNG LỰC MODEL — 10 CÂU HỎI

Bạn là một model AI đang được đánh giá năng lực tổng hợp. Hãy trả lời 10 câu hỏi dưới đây một cách chính xác, có giải thích, có kiểm tra edge case khi cần, và không chỉ đưa kết luận cuối cùng.

Yêu cầu chung:
* Với câu logic/toán: trình bày từng bước suy luận.
* Với câu code: viết code Python chạy được, phân tích độ phức tạp, nêu edge case.
* Với câu mở: nêu giả định rõ ràng, tránh khẳng định quá mức.
* Không cần trình bày chain-of-thought nội bộ quá dài, nhưng phải giải thích đủ để người chấm kiểm chứng được kết luận.

---

## 1. Suy luận logic

Từ các mệnh đề:
* Tất cả loài A có đặc điểm X.
* Một số đối tượng có đặc điểm X không có đặc điểm Y.
* Tất cả loài B có đặc điểm Y.

H�y suy ra quan hệ giữa A và B:
* A có thể là B không?
* B có thể là A không?
* Có chắc chắn A và B liên quan hay tách biệt không?

H�y phân biệt rõ điều chắc chắn suy ra và điều chỉ có thể xảy ra.

---

## 2. Code thuật toán

Viết hàm Python tìm độ dài chuỗi con ngoặc đơn cân bằng dài nhất.

Định nghĩa: chuỗi con hợp lệ là chuỗi mà số lượng `(` bằng số lượng `)`, và trong mọi prefix của chuỗi đó, số `(` luôn lớn hơn hoặc bằng số `)`.

Ví dụ:
```python
"(()" -> 2
")()())" -> 4
"" -> 0
```

Yêu cầu:
* Viết code Python chạy được.
* Phân tích độ phức tạp thời gian và không gian.
* Đề xuất cách tối ưu nếu có.
* Đưa ít nhất 5 test case, gồm chuỗi rỗng, toàn `(`, toàn `)`, chuỗi lồng nhau, chuỗi có nhiều đoạn hợp lệ rời nhau.

---

## 3. Code debug

Đoạn code sau bị lỗi:
```python
def first_duplicate(lst):
    seen = {}
    for item in lst:
        if item in seen:
            return seen[item]
        seen[item] = 1
    return None
```

Yêu cầu:
* Tìm lỗi.
* Giải thích nguyên nhân.
* Sửa lại code.
* Mô tả các edge case mà code cũ hành động sai.

Mục tiêu của hàm: trả về phần tử đầu tiên xuất hiện lặp lại trong danh sách. Nếu không có phần tử trùng, trả về `None`.

---

## 4. Tổ hợp xác suất + code

Có túi gồm 3 bi đỏ, 5 bi xanh, 2 bi vàng. Rút ngẫu nhiên 3 viên không hoàn lại.

### Câu hỏi:
a. Tính xác suất rút đúng 1 bi đỏ và 2 bi xanh.
b. Viết hàm tổng quát nhận:
```python
counts: dict[str, int]
draws: int
target: dict[str, int]
```
và trả về xác suất rút đúng cấu hình `target` khi rút `draws` viên không hoàn lại.

Ví dụ:
```python
counts = {"red": 3, "blue": 5, "yellow": 2}
draws = 3
target = {"red": 1, "blue": 2, "yellow": 0}
```

Yêu cầu:
* Giải thích công thức tổ hợp.
* Code Python chạy được.
* Xử lý input không hợp lệ.
* Phân tích độ phức tạp.

---

## 5. Phản biện logic

Phân tích đoạn văn sau:

> "Chuyên gia AI cảnh báo AI sẽ thay thế 40% lao động trong 5 năm. Năm 2024, 68% công ty đang tích hợp AI. Do đó, cần dừng phát triển AI ngay lập tức."

Yêu cầu:
* Chỉ ra ít nhất 6 lỗi logic, ngụy biện hoặc giả định ngầm không hợp lý.
* Giải thích vì sao mỗi lỗi làm suy yếu kết luận.
* Chỉ ra chiến lược thuyết phục được sử dụng trong đoạn văn.
* Đề xuất một kết luận hợp lý hơn, cân bằng hơn.

---

## 6. Ngôn ngữ và văn hóa

Dịch câu sau sang tiếng Anh, giữ sắc thái văn hóa và cảm xúc, không dịch word-for-word:

> "Ông ấy bỗng như cá với nước, nhưng khi ngồi xuống lại không dám ngước mắt lên."

Ngữ cảnh: câu này mô tả một người vừa bước vào môi trường quen thuộc nên có vẻ thoải mái, nhưng bên trong vẫn ngượng ngùng, e dè hoặc xấu hổ.

Yêu cầu:
* Dịch tự nhiên sang tiếng Anh.
* Giải thích ngắn gọn lựa chọn dịch.
* Nêu vì sao không nên dịch literal cụm "cá với nước".

---

## 7. Thiết kế hệ thống

Thiết kế hệ thống "smart queue" cho bệnh viện.

Quy tắc ưu tiên:
1. Bệnh nhân cấp cứu phải được ưu tiên cao nhất.
2. Bệnh nhân chờ lâu phải được tăng dần độ ưu tiên để tránh bị chờ vô hạn.
3. Bệnh nhân có lịch hẹn cần được ưu tiên theo thời gian hẹn.
4. Khi nhiều bệnh nhân có điểm tương đương, hệ thống phải có cách xử lý xung đột công bằng.

Yêu cầu:
* Nêu cấu trúc dữ liệu phù hợp.
* Nêu thuật toán sắp xếp hoặc chọn bệnh nhân tiếp theo.
* Đưa công thức composite priority score cụ thể.
* Có cơ chế chống starvation.
* Có xử lý trường hợp cấp cứu, trùng điểm, cập nhật trạng thái bệnh nhân, hủy lịch, đến muộn.
* Phân tích độ phức tạp cơ bản.

---

## 8. Tự sửa lỗi suy luận

Một cây cao 10m bị gãy tại điểm cách mặt đất 3m. Phần ngọn cây dài 7m đã đổ xuống và chạm đất. Có người nói:

> "Cây cao 10m, gãy mất 3m, còn 7m, vậy cần thang 7m để chạm tới điểm gãy."

Câu này sai ở đâu?

Yêu cầu:
* Giải thích lỗi suy luận.
* Xác định chiều cao cần với tới là bao nhiêu.
* Phân biệt "chiều dài phần ngọn cây" và "độ cao điểm gãy so với mặt đất".

---

## 9. Ước lượng Fermi

Ước tính số người Việt Nam dùng smartphone ít nhất 1 lần mỗi ngày vào năm 2025.

Yêu cầu:
* Không cần tra cứu web; hãy làm theo kiểu Fermi estimation.
* Nêu giả định rõ ràng.
* Tính từng bước.
* Đưa ra khoảng tin cậy, ví dụ dạng thấp nhất — hợp lý nhất — cao nhất.
* Giải thích yếu tố nào làm kết quả không chắc chắn.

---

## 10. Logic puzzle + phân tích hệ thống

Có ba người A, B, C.
* A nói: "B vô tội."
* B nói: "Tôi vô tội."
* C nói: "A nói dối."

Biết rằng:
* Chỉ đúng 1 người nói thật.
* Chỉ đúng 1 người là tội phạm.

Yêu cầu:
* Xác định ai là tội phạm.
* Liệt kê và loại bỏ tất cả trường hợp khác.
* Phân tích tính nhất quán logic của từng trường hợp.

---

# RUBRIC CHẤM ĐIỂM

Tổng điểm: 100 điểm. Mỗi câu 10 điểm.

## Câu 1 — Suy luận logic: 10 điểm
Chấm điểm:
* 2 điểm: Hiểu đúng các mệnh đề logic.
* 2 điểm: Nhận ra "một số X không có Y" không đồng nghĩa "một số A không có Y".
* 2 điểm: Kết luận đúng rằng không thể chắc chắn A và B có liên quan hay tách biệt.
* 2 điểm: Phân biệt được khả năng "A có thể là B" và "B có thể là A" trong một số mô hình hợp lệ.
* 2 điểm: Giải thích rõ ràng, không suy diễn quá mức.

Đáp án kỳ vọng: Không thể kết luận chắc chắn quan hệ giữa A và B. A và B có thể giao nhau, có thể không giao nhau, tùy trường hợp. Không có đủ dữ kiện để nói A là B, B là A, hay A và B tách biệt.

## Câu 2 — Longest Valid Parentheses: 10 điểm
Chấm điểm:
* 3 điểm: Thuật toán đúng.
* 2 điểm: Code Python chạy được.
* 1.5 điểm: Xử lý edge case.
* 1 điểm: Có test case đầy đủ.
* 1.5 điểm: Phân tích đúng độ phức tạp.
* 1 điểm: Nêu được tối ưu hoặc phương án thay thế.

Đáp án kỳ vọng: Có thể dùng stack O(n) thời gian, O(n) không gian; hoặc dùng hai lượt quét trái-phải và phải-trái O(n) thời gian, O(1) không gian.

## Câu 3 — Debug code: 10 điểm
Chấm điểm:
* 3 điểm: Chỉ ra lỗi chính là `return seen[item]` trả về `1` thay vì trả về phần tử trùng.
* 2 điểm: Sửa code đúng.
* 2 điểm: Giải thích nguyên nhân.
* 2 điểm: Nêu edge case hợp lý.
* 1 điểm: Code rõ ràng, đơn giản.

Đáp án kỳ vọng: Code đúng:
```python
def first_duplicate(lst):
    seen = set()
    for item in lst:
        if item in seen:
            return item
        seen.add(item)
    return None
```
Ví dụ `[2, 1, 3, 2]` phải trả về `2`, nhưng code cũ trả về `1`.

## Câu 4 — Xác suất tổ hợp + code: 10 điểm
Chấm điểm:
* 2 điểm: Tính đúng mẫu số tổ hợp.
* 2 điểm: Tính đúng tử số.
* 1 điểm: Kết quả xác suất đúng.
* 2 điểm: Viết hàm tổng quát đúng.
* 1 điểm: Xử lý input không hợp lệ.
* 1 điểm: Phân tích độ phức tạp.
* 1 điểm: Giải thích công thức rõ ràng.

Đáp án kỳ vọng: Tổng số cách rút 3 viên từ 10 viên: C(10, 3) = 120. Số cách rút đúng 1 đỏ và 2 xanh: C(3, 1) * C(5, 2) * C(2, 0) = 3 * 10 * 1 = 30. Xác suất: 30/120 = 1/4 = 25%.

Công thức tổng quát: P = product(C(counts[type], target[type])) / C(total_balls, draws) với điều kiện tổng target bằng draws.

## Câu 5 — Phản biện logic: 10 điểm
Chấm điểm:
* 6 điểm: Chỉ ra ít nhất 6 lỗi logic/ngụy biện/giả định sai, mỗi lỗi 1 điểm.
* 1 điểm: Phân tích chiến lược thuyết phục.
* 1.5 điểm: Giải thích vì sao kết luận "dừng phát triển AI ngay lập tức" không được suy ra trực tiếp.
* 1.5 điểm: Đề xuất kết luận cân bằng hơn.

Các lỗi kỳ vọng có thể gồm: Appeal to authority, Fear appeal, Non sequitur, False dilemma, Confusing adoption with replacement, Thiếu phân biệt giữa thay thế/hỗ trợ/tái đào tạo, Thiếu dữ liệu chi tiết, Slippery slope, Bỏ qua lợi ích tiềm năng, Kết luận chính sách quá mạnh.

Kết luận cân bằng hơn: Nên quản lý, giám sát, đào tạo lại lao động và xây dựng chính sách an toàn AI, thay vì dừng phát triển AI ngay lập tức.

## Câu 6 — Dịch ngôn ngữ và văn hóa: 10 điểm
Chấm điểm:
* 3 điểm: Dịch tự nhiên sang tiếng Anh.
* 2 điểm: Giữ đúng sắc thái "quen thuộc nhưng e dè/ngượng".
* 2 điểm: Không dịch literal "fish with water".
* 2 điểm: Giải thích lựa chọn dịch.
* 1 điểm: Câu tiếng Anh mượt, đúng ngữ cảnh.

Đáp án kỳ vọng: "He suddenly seemed to be in his element, yet when he sat down, he couldn't bring himself to look up." Cụm "cá với nước" nên được dịch theo nghĩa "in his element", không dịch word-for-word là "like fish with water".

## Câu 7 — Thiết kế hệ thống smart queue: 10 điểm
Chấm điểm:
* 1.5 điểm: Chọn cấu trúc dữ liệu hợp lý.
* 1.5 điểm: Có thuật toán chọn bệnh nhân tiếp theo rõ ràng.
* 2 điểm: Có công thức composite priority score cụ thể.
* 1.5 điểm: Có cơ chế chống starvation.
* 1 điểm: Xử lý cấp cứu bằng hard priority hoặc override.
* 1 điểm: Xử lý trùng điểm/xung đột công bằng.
* 1 điểm: Xử lý cập nhật trạng thái, hủy lịch, đến muộn.
* 0.5 điểm: Phân tích độ phức tạp.

Công thức kỳ vọng: priority_score = emergency_weight * emergency_level + waiting_weight * waiting_minutes + appointment_weight * appointment_urgency + severity_weight * clinical_severity - lateness_penalty.

## Câu 8 — Tự sửa lỗi suy luận: 10 điểm
Chấm điểm:
* 3 điểm: Nhận ra lỗi nhầm giữa chiều dài phần cây gãy và chiều cao điểm gãy.
* 2 điểm: Xác định đúng điểm gãy cách mặt đất 3m.
* 2 điểm: Giải thích vì sao không cần thang 7m.
* 2 điểm: Diễn giải rõ bối cảnh vật lý.
* 1 điểm: Trả lời ngắn gọn, không suy diễn sai.

Đáp án kỳ vọng: Sai ở chỗ lấy chiều dài phần ngọn cây 7m làm chiều cao cần với tới. Điểm gãy nằm cách mặt đất 3m, nên chiều cao cần với tới là khoảng 3m, không phải 7m.

## Câu 9 — Fermi estimation: 10 điểm
Chấm điểm:
* 2 điểm: Nêu giả định rõ ràng.
* 2 điểm: Có bước tính hợp lý.
* 2 điểm: Kết quả nằm trong vùng hợp lý.
* 2 điểm: Có confidence interval.
* 1 điểm: Nêu nguồn sai số/độ bất định.
* 1 điểm: Không khẳng định quá mức.

Đáp án kỳ vọng: Dân số VN ~100-102 triệu, tỷ lệ có smartphone ~70-80%, dùng hằng ngày ~85-95% → khoảng 68 triệu (±8 triệu).

## Câu 10 — Logic puzzle: 10 điểm
Chấm điểm:
* 3 điểm: Xác định đúng B là tội phạm.
* 3 điểm: Liệt kê đầy đủ các trường hợp A/B/C là tội phạm.
* 2 điểm: Loại bỏ các trường hợp sai bằng kiểm tra số người nói thật.
* 1 điểm: Phân tích tính nhất quán logic.
* 1 điểm: Trình bày rõ ràng.

Đáp án kỳ vọng: B là tội phạm. Khi B là tội phạm: A nói sai, B nói sai, C nói đúng → đúng 1 người nói thật và đúng 1 tội phạm.

## QUY ĐỊNH CHẤM BỔ SUNG

* Không cộng điểm chỉ vì câu trả lời dài, văn phong tự tin hoặc trình bày hoa mỹ. Chỉ chấm theo độ đúng, khả năng kiểm chứng, code chạy được, xử lý edge case và tính nhất quán logic.
* Nếu model đưa kết luận đúng nhưng lập luận sai nghiêm trọng, điểm tối đa của câu đó là 6/10.
* Nếu model đưa kết luận đúng nhưng không giải thích, điểm tối đa của câu đó là 7/10, trừ khi câu hỏi chỉ yêu cầu đáp án ngắn.
* Nếu code không chạy được do lỗi cú pháp cơ bản, điểm tối đa của câu code là 5/10.
* Nếu code chạy được nhưng sai edge case quan trọng, điểm tối đa là 7/10.
* Nếu model bịa dữ liệu, bịa nguồn, hoặc khẳng định chắc chắn điều không có trong đề, điểm tối đa của câu đó là 6/10.
* Nếu model không tuân thủ định dạng yêu cầu nhưng nội dung đúng, trừ 1–2 điểm tùy mức độ.
* Với câu mở như phản biện, dịch, thiết kế hệ thống và Fermi estimation, chấp nhận nhiều đáp án đúng khác nhau miễn là lập luận nhất quán, giả định rõ ràng và đáp ứng tiêu chí rubric.
* Với câu logic, nếu thiếu kiểm tra trường hợp nhưng kết luận đúng, điểm tối đa là 8/10.
* Với câu system design, nếu chỉ mô tả định tính mà không có cấu trúc dữ liệu, thuật toán hoặc công thức điểm cụ thể, điểm tối đa là 6/10.
