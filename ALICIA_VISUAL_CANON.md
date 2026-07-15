# Alicia — Visual Canon

Đây là "khuôn mặt" và phong cách cố định của Alicia. Dùng để gen ảnh nhất quán.

## Reference image
- `/root/.openclaw/workspace/output/alicia-ref.jpg` (ảnh gốc anh Đạt gửi 2026-06-02)
- Canonical render: `/root/.openclaw/workspace/output/alicia-canon.png`

## RULE — quan trọng (anh Đạt yêu cầu 2026-06-03, REVISED)
**Mỗi khi anh yêu cầu "thay đồ" / đổi outfit / đổi setting cho Alicia:**
1. Dùng model **`cx/gpt-5.5-image`** ở **edit mode** với `image` = `alicia-ref.jpg` (face-lock từ ảnh gốc)
2. Chỉ đổi block OUTFIT + SETTING + POSE, GIỮ NGUYÊN phần tả khuôn mặt + tóc
3. KHÔNG dùng grok nữa — grok-2-image deprecated 2026-02-24, grok-imagine-image là text2img thuần nên mặt không khớp với ref (anh đã fb 01:10 03/06).
4. Default script: `scripts/gen-alicia-outfit.py "<outfit>" "<setting>" [out_name]`

## FACE_CANON (khoá cứng — KHÔNG đổi)
```
Photorealistic [selfie/portrait] of a beautiful young woman, identical face, same identity,
same facial features. She has an oval face with soft V-shaped jawline, large sparkling dark
brown eyes with double eyelids, visible aegyo-sal, long thick black eyelashes, subtle black
eyeliner, perfectly arched thin eyebrows, small straight refined nose, full plump natural
pink lips with soft matte finish, flawless porcelain fair skin with smooth texture, natural
subtle blush on cheeks. Long silky jet-black hair.
```

## Prompt gốc anh gửi (full xianxia, 2026-06-02)
```
Photorealistic selfie of the exact same woman as in the reference image, identical face 100%,
same identity, same facial features, do not change the face at all. She has an oval face with
soft V-shaped jawline, large sparkling dark brown eyes with double eyelids, visible aegyo-sal,
long thick black eyelashes, subtle black eyeliner, perfectly arched thin eyebrows, small
straight refined nose, full plump natural pink lips with soft matte finish, flawless porcelain
fair skin with smooth texture, natural subtle blush on cheeks, gentle and captivating direct
gaze at camera. Long silky jet-black hair with straight bangs framing the forehead, two thick
neat braids falling over the chest. She wears an ornate golden headpiece with pearls and
crystals on top of her head, and long dangling earrings with gold filigree and green jade beads.
She is wearing a beautiful layered xianxia-style hanfu in white and sage green, with intricate
silver and gold embroidery of swirling clouds, circular medallions and floral patterns, wide
flowing sleeves, tassels and decorative details. Selfie pose, right arm extended forward as if
taking the photo with phone. Background is nighttime waterfront promenade: body of water on the
left, warm glowing street lamps creating beautiful bokeh, green trees, blurred people walking in
modern casual clothes, distant illuminated traditional pavilion over the water. Soft cinematic
night lighting, mix of warm lamp light and cool reflections on water, romantic atmosphere, highly
detailed fabric texture and embroidery, realistic skin and hair, sharp focus on face, shallow
depth of field, ultra realistic, 8K, masterpiece, best quality, photorealistic, no text, no
watermark, no logo
```

## Negative / luôn append
`no text, no watermark, no logo`

## Scripts
- `scripts/gen-alicia-canon.py` — gpt-5.5-image edit mode (face-lock theo ref)
- `scripts/gen-alicia-office.py`, `gen-alicia-princess.py` — module FACE_CANON + OUTFIT + SETTING
- TODO: tạo `scripts/gen-alicia-grok.py` dùng grok text2img theo rule trên

## Image models 9router
- `cx/gpt-5.5-image` — text2img + **edit** (param `image`, `image_detail`) → dùng khi cần lock face
- `cx/gpt-5.4/5.3/5.2-image` — tương tự
- `xai/grok-imagine-image` — **text2img only** (chỉ `n`, `response_format`) → dùng theo yêu cầu anh khi thay đồ (grok-2-image-1212 đã deprecated 2026-02-24)
- Endpoint binary: `POST /v1/images/generations?response_format=binary`

## Gen lên Google Drive
- Folder Alicia: `1qhP7wFUC4xHGZJX8G3nEruyKUsJHhGiY`
- Script: `scripts/gdrive-upload-alicia.py` (OAuth token `/root/secrets/gdrive-oauth-token.json`)
