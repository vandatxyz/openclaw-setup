# Zunef Provider — 9router Integration Report
**Ngày:** 2026-06-26

---

## 1. Tổng quan

Zunef (claude.zunef.com) là reseller Claude API, cung cấp gói **unlimited** dùng **helper-token flow** thay vì raw API key.

### Trang hướng dẫn:
- Client API: https://claude.zunef.com/guide/VpOvy26dfoRyzFHGh4mHFaocttMvIq7Z/client-api
- Claude Code: https://claude.zunef.com/guide/VpOvy26dfoRyzFHGh4mHFaocttMvIq7Z/claude-code

---

## 2. Cơ chế Auth

### Install Token (cố định):
- Là API key trên dashboard Zunef, dùng để xác thực device
- Tương tự API key của các dịch vụ khác

### Helper Token (short-lived):
- Là JWT sống **~15 phút**, lấy từ auth endpoint
- **Device-bound**: mỗi helper token gắn với 1 deviceId
- Nếu đổi deviceId thì session cũ mất hiệu lực, phải gen lại

### Auth Flow:
```
1. Gen deviceId (1 lần, cố định)
2. GET https://claude.zunef.com/api/claude-code/{installToken}/auth?deviceId={deviceId}
   Headers: X-ZUNEF-CLIENT: claude-code, X-Device-Id: {deviceId}
3. Response: helper JWT (Bearer token)
4. Dùng JWT gọi API Claude-compatible
```

### JWT Payload (decoded):
```json
{
  "kind": "claude_code_access",
  "installToken": "VpOvy26dfoRyzFHGh4mHFaocttMvIq7Z",
  "category": "UNLIMITED",
  "client": "claude-code",
  "apiKeyHash": "...",
  "deviceId": "...",
  "iat": 1782458931,
  "iss": "zunef-claude-code",
  "aud": "claude-code",
  "exp": 1782459831  // ~15 phút
}
```

### Test thực tế:
- Models endpoint trả về 22 models (Claude Opus/Sonnet/Haiku, Gemini, DeepSeek, GLM, Kimi, MiniMax...)
- Messages endpoint hoạt động với Claude format, response stream
- Header bắt buộc: `X-ZUNEF-CLIENT: claude-code`, `X-Device-Id`

---

## 3. Cách 9router sẽ gọi API

### API Endpoints:
- Base: `https://claude.zunef.com/v1/ai`
- Messages: `https://claude.zunef.com/v1/ai/messages` (POST, Claude format)
- Models: `https://claude.zunef.com/v1/ai/models` (GET)

### Claude format headers:
```
Authorization: Bearer {helperToken}
Content-Type: application/json
Anthropic-Version: 2023-06-01
X-ZUNEF-CLIENT: claude-code
X-Device-Id: {deviceId}
```

---

## 4. Code đã làm

### Git branch: `feat/zunef-provider` (từ main)

### File 1: `open-sse/providers/registry/zunef.js`
- Registry entry: id="zunef", alias="znf"
- category: "oauth" (vì dùng Bearer token dynamic)
- format: "claude" (dùng Claude-compatible API)
- 22 models (bao gồm Claude, Gemini, DeepSeek, GLM, Kimi, MiniMax...)
- Headers mặc định: Anthropic-Version, X-ZUNEF-CLIENT

### File 2: `open-sse/executors/zunef.js`
- Custom executor extends BaseExecutor
- `needsRefresh()`: decode JWT payload, check `exp` với buffer 5 phút
- `refreshCredentials()`: gọi auth endpoint với installToken + deviceId → lấy helper token mới
- `buildHeaders()`: thêm X-Device-Id header
- `execute()` override: auto-bootstrap helper token trước API call đầu tiên
- DeviceId auto-gen (UUID hex) nếu chưa có, persist trong providerSpecificData

### Các file chưa sửa (cần sửa để hoàn thiện):
- `open-sse/providers/registry/index.js` — đã bị mất? Registry trống chỉ có zunef
- `open-sse/executors/index.js` — thêm `zunef: new ZunefExecutor()`
- `open-sse/services/model.js` — thêm alias `znf` → `zunef` trong ALIAS_TO_PROVIDER_ID
- `src/shared/constants/providers.js` — thêm zunef vào OAUTH_PROVIDERS

---

## 5. Luồng auto-refresh trong 9router

Chat handler (`handlers/chatCore.js`) đã có sẵn:
1. Trước execute: gọi `checkAndRefreshToken()` → kiểm tra `shouldRefreshCredentials()` + `tokenRefresh.js`
2. Sau 401/403: tự động gọi `executor.refreshCredentials()` + retry
3. Lưu credential mới vào DB

Với Zunef, em implement luôn trong `refreshCredentials()` và `needsRefresh()` của executor → auto-refresh mà không cần cron hay logic phụ.

---

## 6. Vấn đề cần giải quyết

⚠️ **Registry đang chỉ có 1 file (zunef.js) trên working tree — các file .js khác bị thiếu**, dù git index có track. Cần kiểm tra lại trạng thái làm việc của `open-sse/providers/registry/`:
- Các file registry khác (claude.js, openai.js...) đang ở đâu?
- Docker image 9router-blue/green có volume mount dùng source code thật không?
- Cần điều chỉnh hướng tiếp cận: sửa source code Docker container trực tiếp? Hoặc tìm đúng thư mục code thật?

---

*Gửi từ Alicia — 9router integration research*
