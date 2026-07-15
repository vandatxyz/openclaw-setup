# 9router — TODO List

> Tổng hợp việc cần làm sau khi audit code (2026-05-19).
> Báo cáo gốc: `reports/9router-optimization-plan.md`

## ⚡ Phase 1 — Quick wins (1-2 ngày, low risk)

Em làm được trong <2h tổng cộng, không phá tính năng.

- [ ] **Q1**: Cache `getSettings()` 3-5s TTL + invalidate hook ở `updateSettings`
  - File: `src/lib/db/repos/settingsRepo.js`
  - Pattern: copy từ `requestDetailsRepo.js:9-14`
  - Tác động: giảm 40-60 DB hit/s

- [ ] **Q2**: Cache `getProviderConnections({provider, isActive})` 2-3s TTL + invalidate ở các update/create/delete
  - File: `src/lib/db/repos/connectionsRepo.js`

- [ ] **Q3**: Round-robin `updateProviderConnection` chuyển sang fire-and-forget
  - File: `src/sse/services/auth.js:131-148`
  - Bỏ `await`, thêm `.catch(()=>{})`

- [ ] **Q4**: Set undici global Agent: keepAlive + connections=64 + `allowH2=true`
  - File: `src/lib/network/initOutboundProxy.js`
  - Reduce TLS handshake cho upstream

- [ ] **Q5**: Skip `accumulatedContent`/`accumulatedThinking` khi `enableObservability=false`
  - File: `open-sse/utils/stream.js:54-58, 142-149`
  - Tác động: giảm 5-20MB RAM peak khi 10 user concurrent

- [ ] **Q6**: Stream `string +=` → `chunks.push(text)` + `.join("")` ở flush
  - File: `open-sse/utils/stream.js`
  - Cap `accumulatedContent` ở 64KB tail + đếm tổng size

- [ ] **Q7**: Default `MITM_DEBUG=0` cho `kiro.js` `dbg()` — chỉ log khi env bật
  - File: `src/mitm/handlers/kiro.js:6-12`
  - Bỏ `appendFileSync` blocking trên hot path

- [ ] **Q8**: Benchmark trước/sau bằng `autocannon -c 10 -d 30 -m POST` trên combo có ≥3 account
  - Đo p50/p95 latency và 429 rate

→ **Combo Q1+Q2+Q3 ước tính giảm 60-80% latency phần "select account" với 10 user.**

---

## 🔧 Phase 2 — Refactor concurrency (1 tuần, medium risk)

- [ ] **F1**: Thay global `selectionMutex` bằng **per-(provider+model) lock** (Map<key, Promise>)
  - File: `src/sse/services/auth.js:8-29`
  - Giảm contention cross-provider
  - Effort: M | Impact: L | Risk: M

- [ ] **F3**: Thêm **per-account semaphore** in-memory với `maxConcurrentPerAccount` configurable
  - File: `src/sse/services/auth.js`
  - Reuse `pendingRequests.byAccount` đã có ở `usageRepo.js:154-167`
  - Default 2-3, tuỳ chỉnh per-provider qua settings UI
  - Tránh dồn 10 req lên 1 account → 429 domino

- [ ] **F8**: Graceful shutdown: track active streams, drain trước `process.exit`
  - File: `src/shared/services/initializeApp.js:71-79`
  - SIGTERM: từ chối request mới (503), chờ N giây cho stream complete
  - Flush observability buffer + token refresh trước exit

- [ ] **F5**: `requestDetails` retention thêm budget theo bytes (không chỉ row count)
  - File: `src/lib/db/repos/requestDetailsRepo.js`
  - Thêm `observabilityMaxBytes` default 50MB
  - Hoặc tách bảng: header (id, ts, provider, model, status) + payload riêng
  - Schedule `VACUUM` 1 lần/ngày off-peak

- [ ] **Setup proxy pool** (nếu anh quyết bật)
  - Lấy NordVPN service credentials → test SOCKS5
  - Hoặc mua Dedicated IP $69/năm
  - Apply per-connection trong UI 9router

---

## 🚀 Phase 3 — Scale & advanced (sau)

- [ ] **F7-extended**: HTTP/2 cho từng provider executor (Anthropic/Google/OpenAI)
  - Benchmark TTFT trước/sau
  - Multiplex 100 stream/socket

- [ ] **Fairness queue per API key**
  - Nếu 10 user dùng 10 API key khác nhau → mỗi key 1 queue riêng
  - Tránh 1 user spam ảnh hưởng 9 người còn lại

- [ ] **Prompt/response cache** (optional)
  - Key: sha256(provider+model+messages+tools+temperature)
  - TTL 5 phút, on/off qua settings
  - Cảnh báo: có thể trả response cũ → user phản đối tính năng này

- [ ] **F10**: Multi-instance support
  - Combo rotation state → DB `kv` scope
  - Per-account counter cũng cần share giữa các pod
  - PM2 cluster hoặc K8s replica

---

## ❓ Câu hỏi cần anh quyết trước khi bắt đầu

1. **10 user là cùng 1 API key hay 10 API key khác nhau?**
   - Cùng 1 key: cần global queue
   - Khác nhau: cần per-key queue (Phase 3)

2. **Multi-instance Phase 2 hay Phase 3?**
   - Phase 2 cần chuẩn bị state share trước

3. **Observability budget**: tăng dung lượng DB hay giảm `maxJsonSize`?
   - Cần xem full request/response → tăng `observabilityMaxBytes`
   - Không cần debug deep → giảm `maxJsonSize` về 2KB

4. **HTTP/2**: anh có dùng outbound proxy bắt buộc không?
   - Một số proxy không cho h2 → cần fallback h1

5. **Response cache**: có làm Phase 3 không?
   - Em recommend không — dễ bug user thấy "AI lặp lại y chang"

6. **Round-robin counter chuyển sang RAM-only?**
   - Chấp nhận sticky reset về 0 sau restart đổi lấy giảm DB write

---

## 🐛 Issues phụ phát hiện được (low priority, tiện làm sau)

- [ ] **F9**: MITM debug log không rotation → `fs.createWriteStream` + rotation 10MB×5
- [ ] **F11**: `appendRequestLog` là no-op nhưng vẫn được gọi nhiều nơi → xoá hết call site
- [ ] **F2-extended**: Cache cho cả `getSettings` ở các handler con (chat, image, embed, tts, stt) thay vì chỉ ở repo

---

## 🎯 Em đề xuất thứ tự thực hiện

```
Tuần 1:  Q1 → Q2 → Q3 → Q8 (benchmark) → Q4 → Q5 → Q6 → Q7
Tuần 2:  F1 → F3 → F8 (3 việc lớn của Phase 2)
Tuần 3:  F5 + cleanup low priority
Sau:     Phase 3 khi anh thật sự lên 10+ user
```

Phase 1 đủ giải quyết được pain anh đang gặp (sus account, 429 dồn). Phase 2 là cho bền lâu.
