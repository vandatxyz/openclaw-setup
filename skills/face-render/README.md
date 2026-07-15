# face-render — Personal workflow note (Alicia)

> Workflow tự gây dựng để tạo lại ảnh chân dung giữ ~90% khuôn mặt người trong ảnh tham khảo.
> Dùng khi anh Đạt hoặc bạn anh gửi 1 ảnh và yêu cầu ghép cảnh / outfit / pose mới.

## Quy tắc consent (BẮT BUỘC kiểm tra trước khi render)

1. **Ảnh là của ai?** Anh Đạt / vợ-người yêu / bạn anh đã đồng ý / model tự sinh
2. **Người trong ảnh có biết & đồng ý không?**
3. **Mục đích là gì?** Cá nhân / quà tặng (rủi ro thấp) hay thương mại / quảng cáo (rủi ro cao, cần consent rõ ràng)
4. Nếu là **người lạ trên mạng** + mục đích **thương mại** → KHÔNG render. Đề xuất hướng hợp pháp.
5. Nếu anh confirm bạn anh đồng ý → ghi note `consent_confirmed_at` vào file output (không spam hỏi lại)

## Workflow chuẩn

### Bước 1 — Nhận ảnh
- Anh gửi ảnh qua Telegram → tự lưu vào `/root/.openclaw/media/inbound/file_NN-...jpg`
- Đọc bằng tool `image` để mô tả face/outfit/vibe (giúp prompt chính xác)

### Bước 2 — Quyết định lưu hay không
| Use case | Lưu vào |
|---|---|
| One-shot ghép ảnh hộ → xong xoá | `/root/.openclaw/workspace/tmp/<job-name>/` |
| Người mẫu chính (long-term) | `/root/.openclaw/workspace/models/<name>/` + tạo `CHARACTER.md` |

### Bước 3 — Render bằng `face_render.py`

```bash
python3 /root/.openclaw/workspace/skills/face-render/face_render.py \
    --ref  /path/to/reference.jpg \
    --scene "describe scene + outfit + pose + lighting in English" \
    --out  /path/to/output.png \
    [--model cx/gpt-5.5-image]
```

Script tự thêm:
- Likeness anchor (~90% giống) ở đầu prompt
- Quality suffix (8K, no plastic, symmetric eyes, 9:16) ở cuối
- Fallback model 5.5 ↔ 5.4 nếu 1 cái 502
- Cooldown 60-120s khi gặp 502 rồi retry

Caller chỉ cần truyền **scene description** thuần — không lo prompt anchor.

### Bước 4 — Bài học từ thực tế (ngày 2026-05-18)

- **`cx/gpt-5.5-image`** chất lượng tốt, nhưng đôi khi cho mặt **doll-like** quá → thêm `"natural realistic, NOT doll-like"` vào scene.
- **`cx/gpt-5.4-image`** ổn định hơn ít, vibe candid hơn — dùng làm fallback.
- **Codex provider** trong 9router chỉ có **1 account** → bị 502 là hết. Plus/Pro entitlement của account có thể hết hạn → cần check.
- Mỗi ảnh 1024×1792 quality hd mất **~135-160s** trên setup hiện tại.
- **Truyền `image` (img2img) là CHÌA KHOÁ** giữ likeness — txt2img thuần (không ref) ra mặt khác hẳn.

### Bước 5 — Dọn dẹp

```bash
# Sau khi anh confirm xong job:
rm -rf /root/.openclaw/workspace/tmp/<job-name>
rm -f /root/.openclaw/media/inbound/file_NN-*.jpg  # nếu là one-shot
```

## Prompt template — scene description

Cấu trúc gợi ý (tiếng Anh để model hiểu chính xác):

```
[OUTFIT]: <chi tiết váy/áo/phụ kiện + chất liệu + màu>
[HAIR]: <kiểu tóc + phụ kiện tóc>
[POSE]: <tư thế + biểu cảm + framing>
[SCENE]: <địa điểm + thời gian + ánh sáng + bokeh background>
[VIBE]: <editorial / candid / luxury / cosy / streetwear>
```

Ví dụ thực tế (Phú Quốc đi biển):
```
OUTFIT: long flowing white silk maxi dress with deep V-neckline and thin spaghetti
straps, plus a sheer white chiffon long beach cover-up draped loosely over shoulders.
HAIR: soft loose beach waves caught in the wind.
POSE: walking serenely along the shoreline mid-stride, holding the side of her dress,
gentle natural smile, three-quarter framing.
SCENE: under tall coconut palms on Phu Quoc beach at early sunrise, soft pastel pink
and peach sunrise sky, calm turquoise sea, golden glitter on wet sand, warm rim light.
VIBE: dreamy tropical luxury Vogue Vacation editorial.
```

## Khi anh muốn lưu thành "Model" dài hạn

Tạo folder `/root/.openclaw/workspace/models/<tên>/` với:
- `reference.jpg` — ảnh gốc (hoặc nhiều ảnh tham khảo `ref-*.jpg`)
- `canon-portrait.png` — bản render đầu tiên anh duyệt → dùng làm anchor cho lần sau
- `CHARACTER.md` — likeness anchor + outfit rotation + render history + consent note

Khi cần nhân vật consistent qua nhiều video → đọc `CHARACTER.md` + dùng `canon-portrait.png` làm `--ref` thay vì ảnh gốc (canon "AI-friendly" hơn → giữ vibe ổn định).

## Kế hoạch cải tiến (sau)

- [ ] Wrap thành tool MCP gọi qua skill, anh chỉ cần `/render-face --ref X --scene Y`
- [ ] Tự detect khi nào nên prompt hỏi consent (nhận ảnh selfie người khác)
- [ ] Thêm support `nanobanana` (Gemini) làm thử khi codex hết quota — chất lượng VTO tốt cho fashion
- [ ] Pipeline: ảnh tĩnh → animate 5s qua Kling/Hailuo (khi anh có API key)
