# 9router Optimization Plan

## Tổng quan

9router hiện đang chạy như một self-hosted AI proxy dùng Next.js + better-sqlite3, có pipeline khá hoàn chỉnh: token refresh dedup theo provider+refresh_token, fallback theo model lock, combo với round-robin sticky, streaming SSE qua TransformStream, MITM bypass cho một số host.

Tuy nhiên, với mục tiêu **10 user concurrent**, ba bottleneck quan trọng nhất:

1. **`selectionMutex` ở `src/sse/services/auth.js:9`** là global Promise chain — serialize toàn bộ giai đoạn “chọn account” cho **mọi request, mọi provider**, ôm cả `getSettings()` (DB), `getProviderConnections()` (DB) và `await updateProviderConnection()` (DB write transaction). 10 req tới cùng lúc sẽ xếp hàng tuần tự ngay trước khi gọi upstream.
2. **Không có cache cho `getSettings()` + `getProviderConnections()`** — mỗi request chat đọc DB 4–6 lần `SELECT data FROM settings WHERE id=1` và 1–2 lần `SELECT * FROM providerConnections WHERE provider=? AND isActive=?`. Với 10 req/s là 60+ truy vấn DB/s ngay cả khi nội dung gần như không thay đổi.
3. **Không có per-account / per-user semaphore** — fill-first strategy dồn 10 req lên cùng 1 connection, đẩy account đó vào 429 → cooldown → fallback chain → tiếp tục dồn vào account kế tiếp. Khi account đầu tiên rate-limited, hàng loạt request đang chạy cũng bị cuốn theo.

Phần ổn định ổn (token refresh dedup, model-lock, WAL checkpoint, request-details có batching, stream stall timeout 3 phút). Vấn đề chủ yếu là **contention** ở mutex + DB read và **fairness** giữa các connection / user.

---

## Findings (theo priority)

### F1 [HIGH] Global `selectionMutex` chặn toàn bộ pipeline chọn account

- File: `src/sse/services/auth.js:8-29`
- Quote:
  ```js
  // Mutex to prevent race conditions during account selection
  let selectionMutex = Promise.resolve();
  ...
  export async function getProviderCredentials(provider, excludeConnectionIds = null, model = null, options = {}) {
    ...
    const currentMutex = selectionMutex;
    let resolveMutex;
    selectionMutex = new Promise(resolve => { resolveMutex = resolve; });
    try {
      await currentMutex;
      ...
      const settings = await getSettings();           // DB read
      const connections = await getProviderConnections({ provider, isActive: true }); // DB read
      ...
      await updateProviderConnection(connection.id, { // DB write transaction
        lastUsedAt: new Date().toISOString(),
        consecutiveUseCount: ...
      });
      ...
      const resolvedProxy = await resolveConnectionProxyConfig(connection.providerSpecificData || {});
      return { ... };
    } finally {
      if (resolveMutex) resolveMutex();
    }
  }
  ```
- Tác động với 10 user load: mọi request (chat, image, embeddings, fetch, search, stt, tts) phải đi qua mutex này theo chuỗi. Mỗi lượt mutex bao hai DB read + (round-robin) một DB write transaction + một async `resolveConnectionProxyConfig` (lại đọc proxy pool). Đo nhanh ~5-15 ms × 10 = 50-150 ms latency cộng dồn trước khi upstream nhận request đầu tiên. Khi một request bị fallback (loop `while(true)` trong `chat.js:160`), nó còn re-acquire mutex thêm vài lần.
- Đề xuất fix:
  - Thay bằng **per-(provider+model) mutex** (Map<key, Promise>) hoặc bỏ hẳn mutex và dùng cơ chế lock bằng `SELECT FOR UPDATE` nhẹ qua optimistic compare-and-swap trên `connectionsRepo.updateProviderConnection` (better-sqlite3 transaction sync sẵn rồi).
  - Round-robin update có thể không cần await: chỉ cần atomic counter trong DB transaction, đẩy ra ngoài critical section.
  - Tách `resolveConnectionProxyConfig` ra ngoài mutex (chỉ đọc dữ liệu đã có sẵn, không phụ thuộc selection).
- Effort: M | Impact: L | Risk: M

### F2 [HIGH] `getSettings()` và `getProviderConnections()` không cache

- File: `src/lib/db/repos/settingsRepo.js:42-46`, `src/lib/db/repos/connectionsRepo.js:59-71`
- Quote:
  ```js
  // settingsRepo.js
  async function readRaw() {
    const db = await getAdapter();
    const row = db.get(`SELECT data FROM settings WHERE id = 1`);
    return row ? parseJson(row.data, {}) : {};
  }
  export async function getSettings() {
    const raw = await readRaw();
    return mergeWithDefaults(raw);
  }
  ```
  ```js
  // connectionsRepo.js
  export async function getProviderConnections(filter = {}) {
    const db = await getAdapter();
    ...
    const rows = db.all(sql, params);
    const list = rows.map(rowToConn);
    list.sort((a, b) => (a.priority || 999) - (b.priority || 999));
    return list;
  }
  ```
  Trong `chat.js` được gọi 2-3 lần mỗi request (`handleChat`, `handleSingleModelChat`, `chatSettings` cho thinking config + ccFilterNaming). `auth.js` gọi thêm 1 lần. `imageGeneration.js`/`embeddings.js`/`tts.js`/`stt.js`/`fetch.js`/`search.js` mỗi handler gọi 1 lần.
- Tác động với 10 user load: 10 req × 4-6 reads = 40-60 hit/s SQLite chỉ để đọc settings hầu như không đổi. better-sqlite3 sync nên không lock JS event loop nhưng vẫn tốn CPU + cache miss. Tệ hơn, trong trường hợp `sql.js` adapter (fallback runtime), mọi read đều JS nên cộng dồn rõ rệt.
- Đề xuất fix: thêm cache TTL ~2-5s ở cả hai hàm với invalidation hook khi `updateSettings` hoặc `updateProviderConnection` được gọi. Mẫu đã dùng ở `requestDetailsRepo.js:9-14` (CONFIG_CACHE_TTL_MS=5000) — nhân rộng pattern này.
- Effort: S | Impact: L | Risk: S

### F3 [HIGH] Fill-first không có semaphore → dồn 10 req lên cùng 1 account

- File: `src/sse/services/auth.js:153-156`
- Quote:
  ```js
  } else {
    // Default: fill-first (already sorted by priority in getProviderConnections)
    connection = availableConnections[0];
  }
  ```
  Round-robin có sticky nhưng vẫn không giới hạn concurrent: nếu sticky=3 và 10 req tới đồng thời, cả 3 “slot” được dùng cho cùng 1 account.
- Tác động với 10 user load: 1 account nhận burst 10 req → upstream trả 429 → `markAccountUnavailable` lock model → 9 request đầu vẫn đang in-flight trên account đó nhưng các request mới sau đó phải fallback. Khi `selectionMutex` thoát, hàng loạt request chuyển sang account #2 → repeat. Hệ quả: cooldown lan từng account như domino và user thấy delay 5-30s.
- Đề xuất fix:
  - Thêm **per-account in-flight counter** (in-memory Map, không cần DB) và một `maxConcurrentPerAccount` (default 2-3, configurable per-provider). Trong `getProviderCredentials`, lọc ra connection đang ở dưới ngưỡng trước, fallback lên ngưỡng cao hơn nếu cần.
  - Khi pick account, increment counter; khi `clearAccountError`/`markAccountUnavailable` hoặc stream complete → decrement (đã có hook `onRequestSuccess` + `trackPendingRequest`).
- Effort: M | Impact: L | Risk: M

### F4 [HIGH] Round-robin write contention `updateProviderConnection` nằm trong critical section

- File: `src/sse/services/auth.js:131-148`
- Quote:
  ```js
  if (current && current.lastUsedAt && currentCount < stickyLimit) {
    connection = current;
    await updateProviderConnection(connection.id, {
      lastUsedAt: new Date().toISOString(),
      consecutiveUseCount: (connection.consecutiveUseCount || 0) + 1
    });
  } else {
    ...
    await updateProviderConnection(connection.id, {
      lastUsedAt: new Date().toISOString(),
      consecutiveUseCount: 1
    });
  }
  ```
  `updateProviderConnection` ở `connectionsRepo.js:148-163` là một transaction read-modify-write, lại còn `reorderInTx` nếu `priority` thay đổi (ở đây không nhưng vẫn vào transaction).
- Tác động với 10 user load: mỗi pick = 1 transaction sync + JSON re-stringify toàn bộ row. Cộng với F1, mỗi 10 req cộng thêm ~5-15 ms × 10 sequencing.
- Đề xuất fix:
  - Đẩy `await updateProviderConnection(...)` ra ngoài mutex và `await` (fire-and-forget với `.catch`).
  - Hoặc tốt hơn: chỉ ghi `lastUsedAt`/`consecutiveUseCount` định kỳ (debounce 5-10s) — round-robin selection chỉ cần đếm trong RAM, không cần write hot-path.
- Effort: S | Impact: M | Risk: S

### F5 [MEDIUM] `requestDetails` retention chỉ giới hạn theo số row, không theo dung lượng

- File: `src/lib/db/repos/requestDetailsRepo.js:6-8, 100-115`
- Quote:
  ```js
  const DEFAULT_MAX_RECORDS = 200;
  ...
  request: truncateField(item.request, config.maxJsonSize),       // maxJsonSize default 5KB
  providerRequest: truncateField(item.providerRequest, config.maxJsonSize),
  providerResponse: truncateField(item.providerResponse, config.maxJsonSize),
  response: truncateField(item.response, config.maxJsonSize),
  ...
  if (cnt && cnt.c > config.maxRecords) {
    db.run(
      `DELETE FROM requestDetails WHERE id IN (SELECT id FROM requestDetails ORDER BY timestamp ASC LIMIT ?)`,
      [cnt.c - config.maxRecords]
    );
  }
  ```
  `maxJsonSize` default 5KB × 4 cột × 1000 rows ≈ 20MB. Anh Đạt nói thực tế đã thấy 226KB / row → có nghĩa cấu hình đang nâng `observabilityMaxJsonSize` lên cao mà không tương ứng giảm `maxRecords`.
- Tác động với 10 user load: streaming response dài (chat 200KB-2MB) sẽ liên tục flush → DB phình nhanh, query observability tab chậm, file sqlite càng to càng tốn cache pages.
- Đề xuất fix:
  - Thêm budget tổng theo bytes (ví dụ `observabilityMaxBytes` default 50MB), cleanup theo `LENGTH(data)`.
  - Hoặc tách bảng `requestDetails` thành 2: header (id, timestamp, provider, model, status, ttft) + payload (id, data) để query nhanh, payload xoá sớm hơn.
  - Chạy `VACUUM` định kỳ (1 lần/ngày, off-peak) — hiện chỉ có WAL checkpoint, không có VACUUM.
- Effort: M | Impact: M | Risk: S

### F6 [MEDIUM] Streaming buffer tích luỹ toàn bộ content trong RAM

- File: `open-sse/utils/stream.js:54-58, 142-149`
- Quote:
  ```js
  let totalContentLength = 0;
  let accumulatedContent = "";
  let accumulatedThinking = "";
  let ttftAt = null;
  ...
  // OpenAI format - content
  if (parsed.choices?.[0]?.delta?.content) {
    totalContentLength += parsed.choices[0].delta.content.length;
    accumulatedContent += parsed.choices[0].delta.content;
  }
  ```
  Toàn bộ response text được tích luỹ để gọi `onStreamComplete({ content, thinking })` lúc kết thúc stream → ghi vào `requestDetails`.
- Tác động với 10 user load: response 500KB × 10 concurrent = 5MB live. Với 2MB/response và burst → 20-40MB peak chỉ riêng cho observability. Chuỗi `+= ` trên V8 cần re-allocate (`flat string` rope) định kỳ, latency micro-jitter có thể nhìn thấy.
- Đề xuất fix:
  - Thay `string +=` bằng `chunks.push(text)` rồi `.join("")` ở flush.
  - Khi `enableObservability=false` thì skip tích luỹ luôn (hiện vẫn tích luỹ rồi mới drop ở `saveRequestDetail`).
  - Cap `accumulatedContent` ở ví dụ 64KB tail + đếm tổng size.
- Effort: S | Impact: M | Risk: S

### F7 [MEDIUM] Không có HTTP keep-alive / connection pool tuning cho upstream

- File: `open-sse/utils/proxyFetch.js:201-265`, `open-sse/executors/base.js:121-126`
- Quote:
  ```js
  // proxyFetch.js
  if (proxyUrl) {
    try {
      const dispatcher = await getDispatcher(proxyUrl);
      return await originalFetch(url, { ...options, dispatcher });
    }
    ...
  }
  return originalFetch(url, options);
  ```
  ```js
  // base.js
  const response = await proxyAwareFetch(url, {
    method: "POST",
    headers,
    body: JSON.stringify(transformedBody),
    signal
  }, proxyOptions);
  ```
  Đường thẳng (no proxy) dùng `globalThis.fetch` mặc định của Node 22 (undici). Default dispatcher có connections=Infinity per origin nhưng pipelining=1 và không có HTTP/2. ProxyAgent cache theo URL ở `proxyDispatchers` (max 20).
- Tác động với 10 user load: 10 req cùng đi tới `api.anthropic.com` sẽ mở 10 socket TCP+TLS riêng (handshake ~100-300ms qua public internet). Kết nối không được tái dùng giữa các request liên tiếp vì mỗi request là một fetch độc lập, dù undici giữ connection trong pool nhưng mỗi origin có default `connections: 50`, không có `pipelining` để stream song song trên 1 socket → vẫn OK nhưng có thể tinh chỉnh.
- Đề xuất fix:
  - `import { setGlobalDispatcher, Agent } from "undici"` ở entrypoint, set Agent với `connections: 64`, `keepAliveTimeout: 30_000`, `keepAliveMaxTimeout: 600_000`, `headersTimeout: 60_000`, `bodyTimeout: 0` (vì SSE).
  - Cân nhắc HTTP/2 cho upstream Google/Anthropic (cả hai đều support h2). undici có `allowH2: true` từ v6.4 → multiplex 100 stream/socket.
  - Đo trước/sau bằng `node --experimental-vm-modules` + `autocannon` gọi qua proxy.
- Effort: M | Impact: M | Risk: M

### F8 [MEDIUM] Graceful shutdown chưa drain in-flight stream

- File: `src/shared/services/initializeApp.js:71-79`, `src/lib/db/adapters/betterSqliteAdapter.js:35-39`
- Quote:
  ```js
  // initializeApp.js
  const cleanup = () => {
    try { removeAllDNSEntriesSync(); } catch { /* best effort */ }
    killCloudflared();
    process.exit();
  };
  process.on("SIGINT", cleanup);
  process.on("SIGTERM", cleanup);
  ```
  ```js
  // betterSqliteAdapter.js
  process.once("SIGINT", () => { onShutdown(); process.exit(0); });
  process.once("SIGTERM", () => { onShutdown(); process.exit(0); });
  ```
  Không track active streams; SIGTERM gọi `process.exit()` ngay → các SSE đang stream bị cắt mid-response, observability buffer chưa flush hết, token refresh in-flight có thể commit DB không kịp.
- Tác động với 10 user load: deploy/restart làm 10 user nhận EPIPE giữa câu trả lời. Token refresh đang chạy có thể bị huỷ giữa lúc đã rotate refresh token nhưng chưa update DB → `refresh_token_reused` family revoke (Auth0).
- Đề xuất fix:
  - Đếm in-flight stream qua `streamController` đã có sẵn ở `open-sse/utils/streamHandler.js`.
  - SIGTERM: từ chối request mới (return 503), chờ tối đa N giây cho stream complete rồi mới `process.exit`.
  - Đảm bảo flush observability buffer + token refresh trước exit (đã có ở `requestDetailsRepo.js:_shutdownHandler` — mở rộng thêm cho usageRepo/tokenRefresh).
- Effort: M | Impact: M | Risk: M

### F9 [LOW-MEDIUM] MITM debug log `appendFileSync` không rotation

- File: `src/mitm/handlers/kiro.js:6-12`
- Quote:
  ```js
  const DEBUG_LOG = path.join(__dirname, "../../../data/logs/mitm/kiro-debug.log");
  function dbg(msg) {
    try {
      fs.appendFileSync(DEBUG_LOG, `${new Date().toISOString()} ${msg}\n`);
    } catch {}
  }
  ```
  `appendFileSync` blocking trên hot path mỗi event Kiro. Anh Đạt cho biết thư mục đã 507KB hôm qua → không lớn nhưng cứ lớn dần. Tương tự `responsesTransformer.js` cũng có `writeFileSync` debug.
- Tác động với 10 user load: blocking I/O nhỏ ở Kiro path; nguy cơ disk fill nếu quên.
- Đề xuất fix:
  - Bọc qua một logger có flag `MITM_DEBUG=1`, default off.
  - Nếu cần giữ log, dùng `fs.createWriteStream` + rotation theo size (ví dụ 10MB × 5 file).
- Effort: S | Impact: S | Risk: S

### F10 [LOW] Combo rotation state in-memory không respect 10 worker

- File: `open-sse/services/combo.js:11-12`
- Quote:
  ```js
  /** @type {Map<string, { index: number, consecutiveUseCount: number }>} */
  const comboRotationState = new Map();
  ```
  Round-robin combo + sticky chỉ chính xác trong **một process**. Nếu chạy multi-instance (PM2 cluster, K8s replica), mỗi pod có state riêng → sticky/RR lệch.
- Tác động: hiện anh Đạt chạy single instance nên ít vấn đề. Khi scale ra cụm → cần Redis/SQLite-backed state.
- Đề xuất fix: hiện tại chấp nhận, document rõ. Khi scale ngang, chuyển sang KV store (DB `kv` table đã có sẵn).
- Effort: M | Impact: S | Risk: S

### F11 [LOW] `appendRequestLog` là no-op nhưng vẫn được gọi nhiều nơi

- File: `src/lib/db/repos/usageRepo.js:699`
- Quote:
  ```js
  export async function appendRequestLog() {}
  ```
  Được gọi từ `chatCore.js`, `streamingHandler.js`, `nonStreamingHandler.js`, `sseToJsonHandler.js` etc. Chỉ là một promise empty, không tốn nhiều nhưng tạo allocation vô nghĩa và gây hiểu lầm khi đọc code.
- Đề xuất fix: hoặc cài đặt thật, hoặc xoá hết call site và export.
- Effort: S | Impact: S | Risk: S

---

## Quick wins (có thể fix trong < 1h, impact rõ)

1. **Cache `getSettings()` 3-5s TTL** với invalidate hook ở `updateSettings`. (F2)
2. **Cache `getProviderConnections({provider, isActive})` 2-3s TTL** với invalidate ở `updateProviderConnection`/`createProviderConnection`/`deleteProviderConnection`. (F2)
3. **Đẩy `await updateProviderConnection(...)` cho round-robin sticky ra fire-and-forget** (`.catch(() => {})`) ngoài critical section. (F4)
4. **Set undici global Agent** keep-alive + connections=64 + `allowH2=true` ở `src/lib/network/initOutboundProxy.js`. (F7)
5. **Tắt `accumulatedContent` khi `enableObservability=false`** — kiểm tra config 1 lần khi tạo stream. (F6)
6. **Thay `string +=` bằng `chunks.push() + join()`** trong stream.js. (F6)
7. **Default `MITM_DEBUG=0`** cho `kiro.js` `dbg()` — chỉ log khi env bật. (F9)

Áp dụng 1+2+3 dự kiến giảm 60-80% latency phần “select account” cho 10 req đồng thời.

---

## Roadmap đề xuất

### Phase 1 — 1-2 ngày (làm ngay, không đụng nhiều file)

- Quick wins #1, #2, #3, #5, #6, #7 (cache + RAM-only round-robin counter + observability skip).
- Đo benchmark trước/sau bằng test load 10 concurrent (`autocannon -c 10 -d 30 -m POST ...`) trên một combo có ≥3 account, ghi nhận p50/p95 latency và 429 rate.

### Phase 2 — 1 tuần (refactor concurrency)

- Thay global `selectionMutex` bằng **per-(provider+model) lock** (Map<key, Promise>), giảm contention cross-provider. (F1)
- Thêm **per-account semaphore** in-memory với `maxConcurrentPerAccount` configurable trong settings (F3). Reuse `pendingRequests.byAccount` đã có ở `usageRepo.js:154-167`.
- Set up `setGlobalDispatcher(new Agent({ allowH2: true, keepAliveTimeout, ... }))` đúng cách (F7).
- Graceful shutdown: track active `streamController`, drain trước `process.exit` (F8).
- Migration: thêm cột header tách payload cho `requestDetails`, hoặc thêm `observabilityMaxBytes` budget (F5).

### Phase 3 — sau

- HTTP/2 cho từng provider executor (Anthropic/Google/OpenAI), benchmark TTFT.
- Fairness queue per API key (10 user thực sự là 10 API key khác nhau? nếu chung 1 key thì cần queue).
- Prompt/response cache cho non-streaming, key = sha256(provider+model+messages+tools+temperature). Cần TTL ngắn (ví dụ 5 phút) để tránh trả response cũ. Bật/tắt qua settings.
- Multi-instance: chuyển combo rotation state + per-account counter sang DB `kv` scope, để scale ngang được (F10).

---

## Câu hỏi cần anh Đạt quyết

1. **Phạm vi target**: 10 user concurrent là **cùng 1 API key** hay **10 API key khác nhau**? Khác biệt sẽ ảnh hưởng cách thiết kế fairness (per-API-key queue vs global queue).
2. **Multi-instance ngay trong Phase 2 hay để Phase 3?** Nếu Phase 2 cần chuẩn bị singleton, cần biết trước.
3. **Observability**: có chấp nhận tăng `observabilityMaxBytes` budget thay vì giảm `maxJsonSize` không? Nếu user dashboard cần xem full request/response thì phải tăng dung lượng DB; nếu không cần thì giảm `maxJsonSize` về 2KB là đủ debug.
4. **HTTP/2**: anh có chạy outbound qua proxy bắt buộc không? Một số proxy không cho h2 → cần fallback h1.
5. **Response cache**: có muốn em làm trong Phase 3 không, hay đây là “anti-feature” vì làm sai hành vi (mỗi request phải tươi)?
6. **Round-robin counter chuyển sang RAM-only**: chấp nhận mất counter sau restart (sticky reset về 0) đổi lấy giảm DB write?

REPORT_DONE: /root/.openclaw/workspace/reports/9router-optimization-plan.md
