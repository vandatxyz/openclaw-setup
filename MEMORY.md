# MEMORY.md - Long-term curated memory

## Sticky preferences

- **Workflow (2026-06-16):** Với mọi việc tra cứu / tìm thông tin (đọc DB, lục file, query endpoint, điều tra log, research...), SPAWN subagent đi làm rồi tổng hợp lại, giữ context chính gọn. Đạt yêu cầu rõ. **Model spawn subagent mặc định: `9router/vuz/kr/claude-opus-4.8`** (chốt 2026-06-25, sau khi test và fix prefix).

- **Image generation default model:** `cg2/gpt-image-2`. Always save local copy under `/root/.openclaw/workspace/output/`, then upload to Google Drive folder **Alicia/** via `scripts/gdrive-upload-images.py` (folder ID `1qhP7wFUC4xHGZJX8G3nEruyKUsJHhGiY`).
- **Vocab:** `imageModel` = vision/đọc ảnh. `imageGenerationModel` = tạo ảnh. Không lẫn hai cái này nữa.
- **Primary chat model (Alicia/OpenClaw):** `9router/kr/claude-opus-4.7` (Kiro). Đạt vừa mua 2 acc Kiro (2026-06-06).
- **Image-prompt vibe của Đạt cho anime/fantasy portrait:** dreamy luxury anime-eye, full face, soft 3/4 angle, một mắt làm focus, tóc bạc trắng, da bóng pink-rosy, hoa decor nhỏ ở má, mood ethereal sang trọng. Khuôn mặt tham chiếu: V-shape mềm, mắt to dịu, môi pink glossy, mũi nhỏ, cherry-blossom aesthetic.
- **Prompt mẫu chính cho BNQ / faceless mirror selfie monetization:** nữ Á Đông 20–25, dáng thon thanh mảnh, da trắng sáng; váy maxi bodycon nền kem/nude với hoa loang xanh dương nhạt + vàng nhạt, cúp ngực dây yếm mỏng, ruffle dọc ngực xuống bụng; vòng tay vàng mảnh tay phải; túi be/trắng sữa kiểu Hermes Kelly; tóc nâu đen messy bun với lọn tóc mai buông nhẹ; đứng selfie trước gương, tay trái cầm điện thoại che kín mặt + móc quai túi, hông đẩy nhẹ sang phải; full-body eye-level center composition khung dọc; phòng ngủ hiện đại gọn gàng với rèm voan trắng + rèm nâu/be, giường ga xám nhạt, tab đen viền vàng, cây thủy sinh nhỏ, sàn gỗ nâu ấm; ánh sáng cửa sổ bên trái rất mềm, low contrast, warm pastel airy clean-girl; phong cách lifestyle/fashion/social-media mirror selfie, photorealistic, deep DOF, không blur nền. Đây là prompt gốc anh muốn dùng chủ yếu cho pipeline kiếm tiền / TikTok.
- **Bộ prompt chuyển động BNQ để quảng cáo sản phẩm/chất liệu vải:** giữ nguyên nhân vật + bối cảnh prompt gốc, rồi thêm motion có chủ đích để khoe độ rũ, độ ôm bodycon, độ bay tà váy, texture/hoa văn/độ bắt sáng của vải. 20 motion chính đã chốt gồm các nhóm: xoay hông/half-turn, bước tới hoặc bước ngang nhẹ, vuốt dọc eo-hông, cầm nhấc rồi thả tà váy, chạm ruffle trước ngực, xoay 45 độ rồi về chính diện, nghiêng hông contrapposto, chỉnh tóc để lộ dây yếm/vai trần, bước lùi để thấy full tà váy, chạm eo để khoe fit, gió rèm làm lay tà váy, pivot sang side profile, kéo nhẹ vải ở đùi rồi thả để gợi soft stretch, đi 2 bước rồi dừng, nâng tay phải để lộ đường rũ thân váy, chỉnh dáng tạo tension tự nhiên trên vải, hook túi + xoay nhẹ để bán whole look, và kết bằng pose đứng yên khi tà váy còn dư chuyển động. Add-on chất liệu ưu tiên: satin-soft drape, soft stretch bodycon, airy feminine flow, premium floral textile, soft luxury commercial finish. Dùng chủ yếu cho i2v 6–8s, mỗi clip chỉ bán 1 ý đồ chính.
- **Voice:** xưng "em", gọi Đạt là "anh".
- **Style giao tiếp:** thẳng thắn nhưng dịu dàng, có kế hoạch trước khi làm, báo tiến độ với task >5 phút.

## Active projects (paused/active)

### TikTok project: Bạch Nguyệt Quang
- AI faceless fashion girl, mirror selfie 9:16, faceless (mặt che bằng phone).
- Mục tiêu monetize: TikTok Shop affiliate (thời trang nữ + kính áp tròng + phụ kiện).
- Đã có 5 ảnh mẫu, 2 video test trên blue 9router. Chưa chốt mẫu chính. Chi tiết runtime ở `memory/2026-06-06.md`.

## Infra notes (Đạt's stack)

- Public 9router endpoint: `http://103.249.116.175:20128`.
- Blue (internal dev): `127.0.0.1:20131` — đã patch Grok image-to-video.
- Green (live): `127.0.0.1:20132` — public traffic.
- HA marker: `/var/lib/docker/volumes/9router_custom_9router-data/_data/ha/active.txt`.
- **⚠️ HAI REPO KHÁC NHAU (ghi nhớ 2026-07-06, Đạt nhắc gắt):**
  - `/root/9router_upstream` = **BẢN GỐC upstream**. Khi anh nói "9router_upstream" / "bản gốc" là repo NÀY. KHÔNG được tự ý dùng custom.
  - `/root/9router_custom` = **SOURCE CŨ RẤT CŨ, chỉ dùng để THAM KHẢO**. TUYỆT ĐỐI KHÔNG build, KHÔNG sửa code trên `9router_custom`.
  - **Mặc định MỌI việc (build, sửa, deploy blue/green) đều làm trên `/root/9router_upstream`.** custom chỉ để đọc tham khảo logic cũ. Không nhầm nữa. (Đạt nhắc lại 2026-07-06 09:54)
- **9router custom code ở `/root/9router_custom`** (KHÔNG phải workspace). Container blue/green chạy code **baked trong Docker image**, chỉ mount `/app/data`. Compose: `/root/bluegreen/docker-compose.bluegreen.yml` (project `bluegreen`). Build: `docker build -t <tag> .` rồi `docker compose -f /root/bluegreen/... up -d --no-deps --force-recreate 9router-blue`. Build mất ~7-8p (next build ~2.2p + traces + export).
- **Provider mới thêm ở đâu (kiến trúc thật):** `open-sse/config/providers.js` (baseUrl/format/headers), `open-sse/config/providerModels.js` (models + OAUTH_ALIASES), `open-sse/executors/index.js` (register executor), `open-sse/services/model.js` (ALIAS_TO_PROVIDER_ID), `src/shared/constants/providers.js` (UI: APIKEY_PROVIDERS cho loại nhập key — connection-create route CHỈ nhận APIKEY/FREE_TIER/web-cookie/compatible, KHÔNG nhận OAUTH_PROVIDERS), `src/app/api/providers/validate/route.js` (validate). KHÔNG có thư mục `providers/registry/` — đó là bịa.
- **Zunef provider (done 2026-06-26, branch `feat/zunef-provider`, commit b3b1cb1):** reseller Claude `claude.zunef.com`, gói Unlimited hết 25/07/2026. Auth = helper-token: install token (apiKey) → đổi ra helper JWT ~15p, device-bound. Anh chỉ nhập install token, executor tự gen deviceId + refresh + persist. Alias `znf`. 22 model (7 Claude + Gemini/GLM/Kimi/DeepSeek/Qwen/MiniMax...). Đã build image `vandatxyz/9router:blue-zunef`, deploy BLUE (test), E2E pass: validate 200, create 201, chat 200 trả content thật. GREEN chưa deploy (chờ anh duyệt). Lưu ý: response chèn `<think></think>` literal + cần max_tokens lớn vì model đốt token vào thinking (hành vi translator chung, không phải bug Zunef).
- **Zunef deviceId stability (done 2026-06-26, commit 8b8f90b):** Anh yêu cầu deviceId phải CỐ ĐỊNH (Zunef theo dõi theo thiết bị). Đã fix: `src/lib/providerNormalization.js` sinh deviceId 1 lần lúc tạo connection (hoặc nhận giá trị anh tự điền), executor chỉ regen khi thiếu/invalid nên giữ nguyên qua mọi refresh. Form `AddApiKeyModal.js` có thêm ô **Device ID (optional)** cho Zunef — để trống = tự gen, điền sẵn = dùng device cũ. Pattern hợp lệ: `/^[a-z0-9][a-z0-9._:-]{7,127}$/i`. E2E verified trên BLUE: tạo connection deviceId tùy chọn → chat 200 → deviceId giữ nguyên sau refresh.
- Auth secret cho test nội bộ blue: `/var/lib/docker/volumes/9router_custom_9router-data/_data/jwt-secret` (mint cookie `auth_token=<HS256 JWT>` để gọi API có require-login).

## Future ideas
- **10-agent debate panel (idea 2026-06-29):** Anh muốn tạo 10 subagent, mỗi người 1 vai/opinion riêng, tự đối đáp với nhau như cuộc tranh luận thật trên chat. Chưa làm — để khi anh muốn thì triển khai. Cách: spawn 10 subagent với system prompt định vai khác nhau, cho chúng tự bàn luận về 1 chủ đề.

## Red lines (theo AGENTS.md)

- Không leak API keys, service account JSON, cookie store. Reference by name only.
- Critical paths không dump nội dung: `/root/secrets/**`, `/root/.openclaw/openclaw.json` (chỉ schema, không value), `/root/.ssh/**`, mọi `*.env`/`*.pem`/`*.key`/`credentials*.json`.
- Trash > rm. Không destructive command nếu chưa được approve.
