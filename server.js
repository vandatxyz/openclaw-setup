/**
 * server.js — key-9router-manager sidecar.
 *
 * Một sản phẩm của Nguyễn Văn Đạt.
 *
 * Listen :18790
 *  - /auth/check (GET)        — nginx auth_request (deprecated, dùng proxy mode)
 *  - /v1/* /api/v1/* /codex/* — proxy + auth + usage tracking
 *  - /admin                   — UI HTML
 *  - /admin/api/keys          — REST: list/create/revoke
 *  - /admin/api/usage         — REST: usage aggregate per key
 *  - /admin/api/login         — POST password → set session cookie
 *  - /admin/api/logout        — POST clear session
 *  - /healthz                 — open
 *
 * ENV:
 *  KM_DATA_DIR             default /root/key-manager/data
 *  KM_ADMIN_USER           default "admin"
 *  KM_ADMIN_PASS_HASH      scrypt hash hex (run setup script lần đầu)
 *  KM_ADMIN_PASS_SALT      scrypt salt hex
 *  KM_SESSION_SECRET       random 32 bytes hex
 *  KM_UPSTREAM             default http://127.0.0.1:20131  (9router blue local)
 *  KM_PORT                 default 18790
 *  KM_BIND                 default 0.0.0.0
 */
"use strict";

const http = require("http");
const url = require("url");
const fs = require("fs");
const fsp = require("fs/promises");
const path = require("path");
const crypto = require("crypto");

const store = require("./lib/store");
const auth = require("./lib/auth");
const log = require("./lib/log");

const PORT = parseInt(process.env.KM_PORT || "18790", 10);
const BIND = process.env.KM_BIND || "0.0.0.0";
const ADMIN_USER = process.env.KM_ADMIN_USER || "admin";
const ADMIN_PASS_HASH = process.env.KM_ADMIN_PASS_HASH || "";
const ADMIN_PASS_SALT = process.env.KM_ADMIN_PASS_SALT || "";
const SESSION_SECRET = process.env.KM_SESSION_SECRET || crypto.randomBytes(32).toString("hex");
const UPSTREAM = process.env.KM_UPSTREAM || "http://127.0.0.1:20131";
const upstreamUrl = new URL(UPSTREAM);

const PUBLIC_DIR = path.join(__dirname, "public");

// ── In-memory session store (process-local, OK cho 1 instance) ────

const sessions = new Map(); // sid -> { exp_ms, ip, role, username?, keyId?, keyName?, keyLast4?, keyScope?, keyExpiresAt?, keyActive? }
const SESSION_TTL_MS = 60 * 60 * 1000; // 1h
const failedAttempts = new Map(); // ip -> { count, blocked_until, window_expires }
const FAIL_WINDOW_MS = 15 * 60 * 1000;  // đếm trong cửa sổ 15 phút
const FAIL_BLOCK_MS = 60 * 60 * 1000;   // chặn 1 giờ khi đủ ngưỡng
const FAIL_THRESHOLD = 5;

function isBlocked(ip) {
  const f = failedAttempts.get(ip);
  if (!f) return false;
  if (f.blocked_until && Date.now() < f.blocked_until) return true;
  const blockExpired = !f.blocked_until || Date.now() >= f.blocked_until;
  const windowExpired = !f.window_expires || Date.now() >= f.window_expires;
  if (blockExpired && windowExpired) failedAttempts.delete(ip);
  return false;
}
function recordFail(ip) {
  const now = Date.now();
  let f = failedAttempts.get(ip);
  if (!f || (f.window_expires && now >= f.window_expires)) {
    f = { count: 0, blocked_until: 0, window_expires: now + FAIL_WINDOW_MS };
  }
  f.count++;
  if (f.count >= FAIL_THRESHOLD) {
    f.blocked_until = now + FAIL_BLOCK_MS;
    log.warn("auth.block", { ip, until_ms: f.blocked_until, count: f.count });
  } else {
    f.window_expires = now + FAIL_WINDOW_MS;
  }
  failedAttempts.set(ip, f);
}
function clearFails(ip) { failedAttempts.delete(ip); }

function newSid() { return crypto.randomBytes(24).toString("hex"); }
function setSession(res, sid, data) {
  sessions.set(sid, { exp_ms: Date.now() + SESSION_TTL_MS, ...data });
  res.setHeader("Set-Cookie",
    `kmsid=${sid}; HttpOnly; SameSite=Strict; Path=/; Max-Age=${SESSION_TTL_MS / 1000}`);
}
function clearSession(res, sid) {
  if (sid) sessions.delete(sid);
  res.setHeader("Set-Cookie", "kmsid=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0");
}
function checkSession(req) {
  const cookie = req.headers.cookie || "";
  const m = cookie.match(/(?:^|;\s*)kmsid=([a-f0-9]+)/);
  if (!m) return null;
  const sid = m[1];
  const s = sessions.get(sid);
  if (!s || s.exp_ms < Date.now()) {
    sessions.delete(sid);
    return null;
  }
  return { sid, ...s };
}

function clientIp(req) {
  const xri = req.headers["x-real-ip"];
  if (xri) return String(xri).split(",")[0].trim();
  const xff = req.headers["x-forwarded-for"];
  if (xff) return String(xff).split(",")[0].trim();
  return req.socket.remoteAddress || "0.0.0.0";
}

function isInternalIp(ip) {
  if (!ip) return false;
  return ip === "127.0.0.1" || ip === "::1" ||
         /^172\.1[789]\./.test(ip) || /^::ffff:127\./.test(ip);
}

// ── HTTP helpers ──────────────────────────────────────────

function send(res, status, body, headers) {
  res.writeHead(status, { "Content-Type": "application/json", ...(headers || {}) });
  res.end(typeof body === "string" ? body : JSON.stringify(body));
}
function send401(res, reason) {
  send(res, 401, { error: { type: "authentication_error", message: `Unauthorized: ${reason || "missing or invalid"}` } });
}
function send403(res, reason) {
  send(res, 403, { error: { type: "authorization_error", message: reason || "forbidden" } });
}

async function readBody(req, max = 5 * 1024 * 1024) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let total = 0;
    req.on("data", c => {
      total += c.length;
      if (total > max) { req.destroy(); return reject(new Error("body too large")); }
      chunks.push(c);
    });
    req.on("end", () => resolve(Buffer.concat(chunks)));
    req.on("error", reject);
  });
}

function extractModel(bodyBuf, parsedUrl) {
  // Path-based (Gemini-style /models/{model}:...)
  const m = parsedUrl.pathname.match(/\/models\/([^/:]+)/);
  if (m) return m[1];
  if (!bodyBuf || bodyBuf.length === 0) return null;
  try {
    const j = JSON.parse(bodyBuf.toString("utf8"));
    return j.model || null;
  } catch { return null; }
}

function vnDayKey(ts) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Saigon",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(ts ? new Date(ts) : new Date());
  const map = Object.fromEntries(parts.map(p => [p.type, p.value]));
  return `${map.year}-${map.month}-${map.day}`;
}

function roughCountTextTokens(s) {
  if (!s) return 0;
  return Math.max(1, Math.ceil(String(s).length / 4));
}

function estimateInputTokensFromValue(v) {
  if (v == null) return 0;
  if (typeof v === "string") return roughCountTextTokens(v);
  if (Array.isArray(v)) return v.reduce((a, x) => a + estimateInputTokensFromValue(x), 0);
  if (typeof v === "object") {
    if (typeof v.text === "string") return roughCountTextTokens(v.text);
    if (typeof v.input === "string") return roughCountTextTokens(v.input);
    if (typeof v.content === "string") return roughCountTextTokens(v.content);
    if (Array.isArray(v.content)) return v.content.reduce((a, x) => a + estimateInputTokensFromValue(x), 0);
    let n = 0;
    for (const [k, val] of Object.entries(v)) {
      if (k === "image" || k === "image_url" || k === "audio" || k === "file") continue;
      n += estimateInputTokensFromValue(val);
    }
    return n;
  }
  return 0;
}

function estimateInputTokens(bodyBuf) {
  if (!bodyBuf || bodyBuf.length === 0) return 0;
  try {
    const j = JSON.parse(bodyBuf.toString("utf8"));
    if (Array.isArray(j.messages)) return estimateInputTokensFromValue(j.messages);
    if (Array.isArray(j.input)) return estimateInputTokensFromValue(j.input);
    if (typeof j.input === "string") return roughCountTextTokens(j.input);
    if (typeof j.prompt === "string") return roughCountTextTokens(j.prompt);
    if (typeof j.contents === "object") return estimateInputTokensFromValue(j.contents);
    return Math.max(1, Math.ceil(bodyBuf.length / 4));
  } catch {
    return Math.max(1, Math.ceil(bodyBuf.length / 4));
  }
}

async function getTodayInputUsageForKey(keyId) {
  const today = vnDayKey();
  let total = 0;
  for await (const u of store.iterUsage()) {
    if (u.key_id !== keyId) continue;
    if (vnDayKey(u.ts) !== today) continue;
    total += u.in || 0;
  }
  return total;
}

function parsePositiveIntOrNull(v) {
  const n = parseInt(v, 10);
  return Number.isFinite(n) && n > 0 ? n : null;
}

function getPeriodWindowForKey(rec, nowMs = Date.now()) {
  const periodDays = parsePositiveIntOrNull(rec.period_days);
  if (!periodDays) return null;
  const createdMs = new Date(rec.created_at || 0).getTime();
  if (!Number.isFinite(createdMs)) return null;
  const periodMs = periodDays * 86400 * 1000;
  const idx = Math.max(0, Math.floor((nowMs - createdMs) / periodMs));
  const startMs = createdMs + idx * periodMs;
  const endMs = startMs + periodMs;
  return {
    period_days: periodDays,
    index: idx,
    start_at: new Date(startMs).toISOString(),
    end_at: new Date(endMs).toISOString(),
  };
}

async function getPeriodInputUsageForKey(rec, nowMs = Date.now()) {
  const win = getPeriodWindowForKey(rec, nowMs);
  if (!win) return { used: 0, window: null };
  const startMs = new Date(win.start_at).getTime();
  const endMs = new Date(win.end_at).getTime();
  let total = 0;
  for await (const u of store.iterUsage()) {
    if (u.key_id !== rec.id) continue;
    const ts = new Date(u.ts).getTime();
    if (!Number.isFinite(ts) || ts < startMs || ts >= endMs) continue;
    total += u.in || 0;
  }
  return { used: total, window: win };
}

// ── Usage parsing ──────────────────────────────────────────

/**
 * Parse usage từ buffered response chunks.
 * Hỗ trợ:
 *  - OpenAI Chat Completions (final JSON or last SSE chunk before [DONE])
 *  - Anthropic Messages SSE (message_start usage + message_delta cumulative)
 */
function parseUsage(buf, contentType) {
  const text = buf.toString("utf8");
  const result = { in: 0, out: 0, cache_create: 0, cache_read: 0 };

  // Try OpenAI non-stream JSON
  if (contentType && contentType.includes("application/json")) {
    try {
      const j = JSON.parse(text);
      if (j.usage) {
        result.in = j.usage.prompt_tokens || j.usage.input_tokens || 0;
        result.out = j.usage.completion_tokens || j.usage.output_tokens || 0;
        result.cache_create = j.usage.cache_creation_input_tokens || 0;
        result.cache_read = j.usage.cache_read_input_tokens || 0;
        return result;
      }
    } catch { /* not JSON, try SSE */ }
  }

  // SSE: scan các dòng "data: {...}"
  const lines = text.split(/\r?\n/);
  for (const line of lines) {
    if (!line.startsWith("data:")) continue;
    const payload = line.slice(5).trim();
    if (!payload || payload === "[DONE]") continue;
    let evt;
    try { evt = JSON.parse(payload); } catch { continue; }

    // Anthropic message_start: input_tokens
    if (evt.type === "message_start" && evt.message && evt.message.usage) {
      result.in = Math.max(result.in, evt.message.usage.input_tokens || 0);
      result.cache_create = Math.max(result.cache_create, evt.message.usage.cache_creation_input_tokens || 0);
      result.cache_read = Math.max(result.cache_read, evt.message.usage.cache_read_input_tokens || 0);
    }
    // Anthropic message_delta: usage cumulative output
    if (evt.type === "message_delta" && evt.usage) {
      if (typeof evt.usage.output_tokens === "number") result.out = evt.usage.output_tokens;
      if (typeof evt.usage.input_tokens === "number") result.in = Math.max(result.in, evt.usage.input_tokens);
    }
    // OpenAI streaming: usage in last chunk
    if (evt.usage) {
      result.in = Math.max(result.in, evt.usage.prompt_tokens || evt.usage.input_tokens || 0);
      result.out = Math.max(result.out, evt.usage.completion_tokens || evt.usage.output_tokens || 0);
    }
  }
  return result;
}

// ── Proxy /v1/, /api/v1/, /codex/ ─────────────────────────

const API_PREFIXES = ["/v1/", "/api/v1/", "/codex/"];
function isApiPath(pathname) {
  return API_PREFIXES.some(p => pathname.startsWith(p));
}

async function proxyToUpstream(req, res, parsedUrl, body, ctx) {
  const upReq = http.request({
    host: upstreamUrl.hostname,
    port: parseInt(upstreamUrl.port || "80", 10),
    path: parsedUrl.path,
    method: req.method,
    headers: {
      ...req.headers,
      host: upstreamUrl.host,
      "x-km-key-id": ctx.keyId || "internal",
      "x-km-key-name": ctx.keyName || "internal",
    },
  }, (upRes) => {
    res.writeHead(upRes.statusCode, upRes.headers);
    const ct = upRes.headers["content-type"] || "";

    // Tee chunks for usage parsing
    const chunks = [];
    let bytesTotal = 0;
    const MAX_TEE = 256 * 1024; // chỉ giữ 256KB cuối cho parse
    upRes.on("data", chunk => {
      const ok = res.write(chunk);
      bytesTotal += chunk.length;
      chunks.push(chunk);
      // Trim buffer to last MAX_TEE bytes
      let total = chunks.reduce((a, c) => a + c.length, 0);
      while (total > MAX_TEE && chunks.length > 1) {
        total -= chunks.shift().length;
      }
      if (!ok) {
        upRes.pause();
        res.once("drain", () => upRes.resume());
      }
    });
    upRes.on("end", () => {
      res.end();
      try {
        const buf = Buffer.concat(chunks);
        const usage = parseUsage(buf, ct);
        if ((usage.in || usage.out || usage.cache_create || usage.cache_read) && ctx.keyId) {
          store.appendUsage({
            ts: new Date().toISOString(),
            key_id: ctx.keyId,
            model: ctx.model || null,
            in: usage.in,
            out: usage.out,
            cache_create: usage.cache_create,
            cache_read: usage.cache_read,
            bytes: bytesTotal,
            status: upRes.statusCode,
          }).catch(e => log.err("usage.append", { err: e.message }));
        }
      } catch (e) {
        log.err("usage.parse", { err: e.message });
      }
    });
    upRes.on("error", e => {
      log.err("upstream.error", { err: e.message });
      try { res.end(); } catch {}
    });
  });
  upReq.on("error", (e) => {
    log.err("upstream.connect.error", { err: e.message });
    if (!res.headersSent) send(res, 502, { error: { type: "upstream_error", message: e.message } });
  });
  if (body && body.length > 0) upReq.write(body);
  upReq.end();
}

// ── Auth handlers ─────────────────────────────────────────

async function handleApiCall(req, res, parsedUrl) {
  const ip = clientIp(req);
  const body = await readBody(req);
  const model = extractModel(body, parsedUrl);

  // Internal IPs bypass (Antigravity loopback, etc)
  if (isInternalIp(ip)) {
    return proxyToUpstream(req, res, parsedUrl, body, { keyId: null, model });
  }

  // Verify Bearer key
  const data = await store.readKeys();
  const v = auth.verifyKey(req.headers.authorization, data.keys, model);
  if (!v.ok) {
    log.warn("api.unauthorized", { ip, reason: v.reason, path: parsedUrl.pathname });
    return send401(res, v.reason);
  }

  const rec = v.keyRecord;
  const estimatedIn = estimateInputTokens(body);
  const dailyLimit = parsePositiveIntOrNull(rec.daily_input_token_limit);
  if (dailyLimit) {
    const usedToday = await getTodayInputUsageForKey(rec.id);
    if (usedToday + estimatedIn > dailyLimit) {
      log.warn("quota.daily_input.exceeded", { ip, key_id: rec.id, usedToday, estimatedIn, dailyLimit, path: parsedUrl.pathname });
      return send(res, 429, {
        error: {
          type: "quota_error",
          message: "Daily input token limit exceeded for this key",
          scope: "daily_input_tokens",
          limit: dailyLimit,
          used_today: usedToday,
          estimated_request_input: estimatedIn,
          remaining: Math.max(0, dailyLimit - usedToday),
          reset_tz: "Asia/Saigon",
        }
      });
    }
  }

  const periodLimit = parsePositiveIntOrNull(rec.period_input_token_limit);
  const periodDays = parsePositiveIntOrNull(rec.period_days);
  if (periodLimit && periodDays) {
    const periodUsage = await getPeriodInputUsageForKey(rec);
    const usedPeriod = periodUsage.used || 0;
    const window = periodUsage.window;
    if (usedPeriod + estimatedIn > periodLimit) {
      log.warn("quota.period_input.exceeded", { ip, key_id: rec.id, usedPeriod, estimatedIn, periodLimit, periodDays, path: parsedUrl.pathname });
      return send(res, 429, {
        error: {
          type: "quota_error",
          message: `Input token limit exceeded for ${periodDays}-day cycle of this key`,
          scope: "period_input_tokens",
          limit: periodLimit,
          used_period: usedPeriod,
          estimated_request_input: estimatedIn,
          remaining: Math.max(0, periodLimit - usedPeriod),
          period_days: periodDays,
          window_start: window && window.start_at,
          window_end: window && window.end_at,
        }
      });
    }
  }

  // Update last_used + counter (best effort, don't block proxy)
  rec.last_used_at = new Date().toISOString();
  rec.use_count = (rec.use_count || 0) + 1;
  store.writeKeys(data).catch(e => log.err("keys.write", { err: e.message }));

  return proxyToUpstream(req, res, parsedUrl, body, {
    keyId: rec.id, keyName: rec.name, model,
  });
}

// ── Admin handlers ────────────────────────────────────────

function requirePortal(req, res) {
  const sess = checkSession(req);
  if (!sess) {
    send401(res, "session required");
    return null;
  }
  return sess;
}

function requireAdmin(req, res) {
  const sess = requirePortal(req, res);
  if (!sess) return null;
  if (sess.role !== "admin") {
    send403(res, "admin required");
    return null;
  }
  return sess;
}

async function adminLogin(req, res) {
  const ip = clientIp(req);
  if (isBlocked(ip)) {
    log.warn("login.blocked", { ip });
    return send403(res, "IP blocked due to too many failed attempts");
  }
  const body = await readBody(req, 4096);
  let creds;
  try { creds = JSON.parse(body.toString("utf8") || "{}"); }
  catch { return send(res, 400, { error: "bad json" }); }

  const loginType = creds.login_type === "customer" ? "customer" : "admin";
  if (loginType === "customer") {
    const plainKey = String(creds.api_key || "").trim();
    if (!plainKey) {
      recordFail(ip);
      log.audit("customer.login.fail", { ip, reason: "missing_key" });
      return send401(res, "invalid api key");
    }
    const data = await store.readKeys();
    const v = auth.verifyKey(`Bearer ${plainKey}`, data.keys, null);
    if (!v.ok) {
      recordFail(ip);
      log.audit("customer.login.fail", { ip, reason: v.reason });
      return send401(res, "invalid api key");
    }
    const rec = v.keyRecord;
    clearFails(ip);
    const sid = newSid();
    setSession(res, sid, {
      ip,
      role: "customer",
      keyId: rec.id,
      keyName: rec.name,
      keyLast4: rec.last4 || "????",
      keyScope: rec.scope || ["*"],
      keyExpiresAt: rec.expires_at || null,
      keyCreatedAt: rec.created_at || null,
      keyActive: rec.active !== false,
      keyDailyInputTokenLimit: parsePositiveIntOrNull(rec.daily_input_token_limit),
      keyPeriodDays: parsePositiveIntOrNull(rec.period_days),
      keyPeriodInputTokenLimit: parsePositiveIntOrNull(rec.period_input_token_limit),
    });
    log.audit("customer.login.ok", { ip, key_id: rec.id, key_name: rec.name });
    return send(res, 200, { ok: true, role: "customer" });
  }

  const u = creds.username || "";
  const p = creds.password || "";
  if (u !== ADMIN_USER) {
    recordFail(ip);
    log.audit("login.fail", { ip, username: u, reason: "user" });
    return send401(res, "invalid credentials");
  }
  if (!ADMIN_PASS_HASH || !ADMIN_PASS_SALT) {
    log.err("login.no_hash_configured");
    return send(res, 500, { error: "admin password not configured" });
  }
  const ok = await auth.verifyPassword(p, ADMIN_PASS_SALT, ADMIN_PASS_HASH);
  if (!ok) {
    recordFail(ip);
    log.audit("login.fail", { ip, username: u, reason: "password" });
    return send401(res, "invalid credentials");
  }
  clearFails(ip);
  const sid = newSid();
  setSession(res, sid, { ip, role: "admin", username: u });
  log.audit("login.ok", { ip, username: u });
  send(res, 200, { ok: true, role: "admin" });
}

async function adminLogout(req, res) {
  const sess = checkSession(req);
  clearSession(res, sess && sess.sid);
  send(res, 200, { ok: true });
}

async function adminListKeys(req, res) {
  const sess = requireAdmin(req, res);
  if (!sess) return;
  const data = await store.readKeys();
  const masked = [];
  for (const k of data.keys) {
    const periodUsage = await getPeriodInputUsageForKey(k);
    masked.push({
      id: k.id, name: k.name,
      created_at: k.created_at,
      expires_at: k.expires_at,
      last_used_at: k.last_used_at,
      use_count: k.use_count || 0,
      scope: k.scope || ["*"],
      active: k.active !== false,
      last4: k.last4 || "????",
      daily_input_token_limit: parsePositiveIntOrNull(k.daily_input_token_limit),
      daily_input_token_used: await getTodayInputUsageForKey(k.id),
      daily_input_token_day: vnDayKey(),
      daily_input_token_reset_tz: "Asia/Saigon",
      period_days: parsePositiveIntOrNull(k.period_days),
      period_input_token_limit: parsePositiveIntOrNull(k.period_input_token_limit),
      period_input_token_used: periodUsage.used || 0,
      period_window_start: periodUsage.window && periodUsage.window.start_at,
      period_window_end: periodUsage.window && periodUsage.window.end_at,
    });
  }
  send(res, 200, { keys: masked });
}

async function adminCreateKey(req, res) {
  const sess = requireAdmin(req, res);
  if (!sess) return;
  const body = await readBody(req, 4096);
  let req_;
  try { req_ = JSON.parse(body.toString("utf8") || "{}"); }
  catch { return send(res, 400, { error: "bad json" }); }
  const name = (req_.name || "").trim().slice(0, 80);
  const expires_in_days = parseInt(req_.expires_in_days, 10);
  const daily_input_token_limit = parseInt(req_.daily_input_token_limit, 10);
  const period_input_token_limit = parseInt(req_.period_input_token_limit, 10);
  const period_days = parseInt(req_.period_days, 10);
  const scope = Array.isArray(req_.scope) && req_.scope.length > 0
    ? req_.scope.filter(s => /^[a-z]+\/(\*|[a-z0-9.-]+)$|^\*$/.test(s)).slice(0, 10)
    : ["*"];
  if (!name) return send(res, 400, { error: "name required" });

  const data = await store.readKeys();
  const plain = store.generateKey();
  const id = store.newKeyId();
  const now = new Date();
  const rec = {
    id, name,
    key_hash: store.hashKey(plain),
    last4: plain.slice(-4),
    created_at: now.toISOString(),
    expires_at: (Number.isFinite(expires_in_days) && expires_in_days > 0)
      ? new Date(now.getTime() + expires_in_days * 86400 * 1000).toISOString()
      : null,
    last_used_at: null,
    use_count: 0,
    scope,
    active: true,
    daily_input_token_limit: Number.isFinite(daily_input_token_limit) && daily_input_token_limit > 0 ? daily_input_token_limit : null,
    period_input_token_limit: Number.isFinite(period_input_token_limit) && period_input_token_limit > 0 ? period_input_token_limit : null,
    period_days: ([7, 15, 30].includes(period_days) && Number.isFinite(period_input_token_limit) && period_input_token_limit > 0) ? period_days : null,
  };
  data.keys.push(rec);
  await store.writeKeys(data);
  log.audit("key.create", { id, name, by: sess.ip });
  send(res, 201, { key: { ...rec, plain_key: plain } });
}

async function adminRevokeKey(req, res, id, parsedUrl) {
  const sess = requireAdmin(req, res);
  if (!sess) return;
  const hard = parsedUrl.query && (parsedUrl.query.hard === "1" || parsedUrl.query.hard === "true");
  const data = await store.readKeys();
  const idx = data.keys.findIndex(k => k.id === id);
  if (idx < 0) return send(res, 404, { error: "not found" });
  if (hard) {
    const removed = data.keys.splice(idx, 1)[0];
    await store.writeKeys(data);
    log.audit("key.delete_permanent", { id, name: removed.name, by: sess.ip });
  } else {
    data.keys[idx].active = false;
    data.keys[idx].revoked_at = new Date().toISOString();
    await store.writeKeys(data);
    log.audit("key.revoke", { id, by: sess.ip });
  }
  send(res, 200, { ok: true, hard });
}

async function adminUpdateKeyExpiry(req, res, id) {
  const sess = requireAdmin(req, res);
  if (!sess) return;
  const body = await readBody(req, 4096);
  let req_;
  try { req_ = JSON.parse(body.toString("utf8") || "{}"); }
  catch { return send(res, 400, { error: "bad json" }); }

  const data = await store.readKeys();
  const idx = data.keys.findIndex(k => k.id === id);
  if (idx < 0) return send(res, 404, { error: "not found" });

  const key = data.keys[idx];
  const prev = key.expires_at || null;
  let next = null;

  if (req_ && req_.permanent === true) {
    next = null;
  } else if (typeof req_.expires_at === "string" && req_.expires_at.trim()) {
    const ms = new Date(req_.expires_at).getTime();
    if (!Number.isFinite(ms)) return send(res, 400, { error: "invalid expires_at" });
    next = new Date(ms).toISOString();
  } else if (Number.isFinite(parseInt(req_.extend_days, 10))) {
    const days = parseInt(req_.extend_days, 10);
    if (days <= 0) return send(res, 400, { error: "extend_days must be > 0" });
    const baseMs = key.expires_at && Number.isFinite(new Date(key.expires_at).getTime())
      ? Math.max(Date.now(), new Date(key.expires_at).getTime())
      : Date.now();
    next = new Date(baseMs + days * 86400 * 1000).toISOString();
  } else {
    return send(res, 400, { error: "expires_at or permanent or extend_days required" });
  }

  key.expires_at = next;
  key.updated_at = new Date().toISOString();
  await store.writeKeys(data);
  log.audit("key.expiry.update", { id, name: key.name, by: sess.ip, prev_expires_at: prev, next_expires_at: next });
  send(res, 200, {
    ok: true,
    key: {
      id: key.id,
      name: key.name,
      expires_at: key.expires_at,
      active: key.active !== false,
      last4: key.last4 || "????",
    }
  });
}

async function adminUpdateKeyQuota(req, res, id) {
  const sess = requireAdmin(req, res);
  if (!sess) return;
  const body = await readBody(req, 4096);
  let req_;
  try { req_ = JSON.parse(body.toString("utf8") || "{}"); }
  catch { return send(res, 400, { error: "bad json" }); }

  const data = await store.readKeys();
  const idx = data.keys.findIndex(k => k.id === id);
  if (idx < 0) return send(res, 404, { error: "not found" });
  const key = data.keys[idx];
  const prevDaily = parsePositiveIntOrNull(key.daily_input_token_limit);
  const prevPeriodLimit = parsePositiveIntOrNull(key.period_input_token_limit);
  const prevPeriodDays = parsePositiveIntOrNull(key.period_days);
  const nextDailyRaw = parseInt(req_.daily_input_token_limit, 10);
  const nextPeriodRaw = parseInt(req_.period_input_token_limit, 10);
  const nextPeriodDaysRaw = parseInt(req_.period_days, 10);
  key.daily_input_token_limit = Number.isFinite(nextDailyRaw) && nextDailyRaw > 0 ? nextDailyRaw : null;
  key.period_input_token_limit = Number.isFinite(nextPeriodRaw) && nextPeriodRaw > 0 ? nextPeriodRaw : null;
  key.period_days = (key.period_input_token_limit && [7, 15, 30].includes(nextPeriodDaysRaw)) ? nextPeriodDaysRaw : null;
  key.updated_at = new Date().toISOString();
  await store.writeKeys(data);
  log.audit("key.quota.update", {
    id, name: key.name, by: sess.ip,
    prev_daily_input_token_limit: prevDaily,
    next_daily_input_token_limit: key.daily_input_token_limit,
    prev_period_input_token_limit: prevPeriodLimit,
    next_period_input_token_limit: key.period_input_token_limit,
    prev_period_days: prevPeriodDays,
    next_period_days: key.period_days,
  });
  send(res, 200, { ok: true, key: {
    id: key.id, name: key.name,
    daily_input_token_limit: key.daily_input_token_limit,
    period_input_token_limit: key.period_input_token_limit,
    period_days: key.period_days,
  } });
}

async function adminUsage(req, res, parsedUrl) {
  const sess = requirePortal(req, res);
  if (!sess) return;
  const q = parsedUrl.query || {};
  const sinceMs = q.since ? new Date(q.since).getTime() : 0;
  const filterKeyId = sess.role === "customer" ? sess.keyId : (q.key_id || null);
  const totals = {}; // key_id -> { in, out, cache_create, cache_read, requests, byModel, byDay, byDayInput, byDayOutput }
  for await (const u of store.iterUsage()) {
    if (sinceMs && new Date(u.ts).getTime() < sinceMs) continue;
    const id = u.key_id || "unknown";
    if (filterKeyId && id !== filterKeyId) continue;
    if (!totals[id]) totals[id] = { in: 0, out: 0, cache_create: 0, cache_read: 0, requests: 0, byModel: {}, byDay: {}, byDayInput: {}, byDayOutput: {} };
    totals[id].in += u.in || 0;
    totals[id].out += u.out || 0;
    totals[id].cache_create += u.cache_create || 0;
    totals[id].cache_read += u.cache_read || 0;
    totals[id].requests += 1;
    const m = u.model || "unknown";
    if (!totals[id].byModel[m]) totals[id].byModel[m] = { requests: 0, in: 0, out: 0, cache_create: 0, cache_read: 0 };
    totals[id].byModel[m].requests += 1;
    totals[id].byModel[m].in += u.in || 0;
    totals[id].byModel[m].out += u.out || 0;
    totals[id].byModel[m].cache_create += u.cache_create || 0;
    totals[id].byModel[m].cache_read += u.cache_read || 0;
    const day = u.ts ? vnDayKey(u.ts) : null;
    if (day) {
      totals[id].byDay[day] = (totals[id].byDay[day] || 0) + 1;
      totals[id].byDayInput[day] = (totals[id].byDayInput[day] || 0) + (u.in || 0);
      totals[id].byDayOutput[day] = (totals[id].byDayOutput[day] || 0) + (u.out || 0);
    }
  }
  send(res, 200, { totals, scope: sess.role === "customer" ? "self" : "all", dayKey: vnDayKey(), dayTz: "Asia/Saigon" });
}

async function adminUsageRecent(req, res, parsedUrl) {
  const sess = requirePortal(req, res);
  if (!sess) return;
  const q = parsedUrl.query || {};
  const limit = Math.min(parseInt(q.limit, 10) || 100, 500);
  const filterKeyId = sess.role === "customer" ? sess.keyId : (q.key_id || null);
  const records = [];
  for await (const u of store.iterUsage()) {
    if (filterKeyId && (u.key_id || "unknown") !== filterKeyId) continue;
    records.push(u);
  }
  records.reverse();
  send(res, 200, { records: records.slice(0, limit), total: records.length, scope: sess.role === "customer" ? "self" : "all" });
}

// ── Static files ──────────────────────────────────────────

async function serveStatic(req, res, file) {
  const full = path.join(PUBLIC_DIR, file);
  if (!full.startsWith(PUBLIC_DIR)) return send(res, 400, { error: "bad path" });
  try {
    const data = await fsp.readFile(full);
    const ext = path.extname(full).toLowerCase();
    const ct = { ".html": "text/html; charset=utf-8", ".js": "application/javascript", ".css": "text/css", ".svg": "image/svg+xml" }[ext] || "application/octet-stream";
    res.writeHead(200, { "Content-Type": ct, "Cache-Control": "no-store" });
    res.end(data);
  } catch (e) {
    if (e.code === "ENOENT") return send(res, 404, { error: "not found" });
    log.err("static", { err: e.message });
    return send(res, 500, { error: "server error" });
  }
}

// ── Main router ───────────────────────────────────────────

async function router(req, res) {
  const parsedUrl = url.parse(req.url, true);
  const pathname = parsedUrl.pathname;
  const ip = clientIp(req);

  try {
    // Health
    if (pathname === "/healthz") return send(res, 200, { ok: true, ts: Date.now() });

    // API proxy
    if (isApiPath(pathname)) return await handleApiCall(req, res, parsedUrl);

    // Admin login (no session required)
    if (pathname === "/admin/api/login" && req.method === "POST") return await adminLogin(req, res);
    if (pathname === "/admin/api/logout" && req.method === "POST") return await adminLogout(req, res);

    // Admin REST
    if (pathname === "/admin/api/keys" && req.method === "GET") return await adminListKeys(req, res);
    if (pathname === "/admin/api/keys" && req.method === "POST") return await adminCreateKey(req, res);
    const mRevoke = pathname.match(/^\/admin\/api\/keys\/(key_[A-Za-z0-9_-]+)$/);
    if (mRevoke && req.method === "DELETE") return await adminRevokeKey(req, res, mRevoke[1], parsedUrl);
    const mExpiry = pathname.match(/^\/admin\/api\/keys\/(key_[A-Za-z0-9_-]+)\/expiry$/);
    if (mExpiry && req.method === "PATCH") return await adminUpdateKeyExpiry(req, res, mExpiry[1]);
    const mQuota = pathname.match(/^\/admin\/api\/keys\/(key_[A-Za-z0-9_-]+)\/quota$/);
    if (mQuota && req.method === "PATCH") return await adminUpdateKeyQuota(req, res, mQuota[1]);
    if (pathname === "/admin/api/usage" && req.method === "GET") return await adminUsage(req, res, parsedUrl);
    if (pathname === "/admin/api/usage/recent" && req.method === "GET") return await adminUsageRecent(req, res, parsedUrl);
    if (pathname === "/admin/api/me" && req.method === "GET") {
      const sess = checkSession(req);
      if (!sess) return send(res, 401, { ok: false });
      return send(res, 200, {
        ok: true,
        ip: sess.ip,
        role: sess.role || "admin",
        username: sess.username || null,
        key: sess.role === "customer" ? {
          id: sess.keyId,
          name: sess.keyName,
          last4: sess.keyLast4,
          scope: sess.keyScope || ["*"],
          expires_at: sess.keyExpiresAt || null,
          active: sess.keyActive !== false,
          daily_input_token_limit: sess.keyDailyInputTokenLimit ?? null,
          daily_input_token_used: sess.keyId ? await getTodayInputUsageForKey(sess.keyId) : 0,
          daily_input_token_day: vnDayKey(),
          daily_input_token_reset_tz: "Asia/Saigon",
          period_days: sess.keyPeriodDays ?? null,
          period_input_token_limit: sess.keyPeriodInputTokenLimit ?? null,
          ...(sess.keyId ? await (async () => {
            const rec = { id: sess.keyId, created_at: sess.keyCreatedAt, period_days: sess.keyPeriodDays, period_input_token_limit: sess.keyPeriodInputTokenLimit };
            const p = await getPeriodInputUsageForKey(rec);
            return {
              period_input_token_used: p.used || 0,
              period_window_start: p.window && p.window.start_at,
              period_window_end: p.window && p.window.end_at,
            };
          })() : { period_input_token_used: 0, period_window_start: null, period_window_end: null }),
        } : null,
      });
    }

    // Admin UI
    if (pathname === "/admin" || pathname === "/admin/") return await serveStatic(req, res, "index.html");
    if (pathname.startsWith("/admin/static/")) return await serveStatic(req, res, pathname.replace("/admin/static/", ""));

    return send(res, 404, { error: "not found" });
  } catch (e) {
    log.err("router.error", { err: e.message, stack: e.stack && e.stack.split("\n").slice(0, 3) });
    if (!res.headersSent) send(res, 500, { error: "server error" });
  }
}

// ── Server ────────────────────────────────────────────────

// Periodic cleanup of expired sessions + fail counters (every 5 min)
setInterval(() => {
  const now = Date.now();
  for (const [sid, s] of sessions) if (s.exp_ms < now) sessions.delete(sid);
  for (const [ip, f] of failedAttempts) {
    const blockExpired = !f.blocked_until || now >= f.blocked_until;
    const windowExpired = !f.window_expires || now >= f.window_expires;
    if (blockExpired && windowExpired) failedAttempts.delete(ip);
  }
}, 5 * 60 * 1000).unref();

(async () => {
  await store.ensureDir();
  if (!ADMIN_PASS_HASH || !ADMIN_PASS_SALT) {
    log.warn("admin password not configured (KM_ADMIN_PASS_HASH/SALT)");
  }
  const server = http.createServer(router);
  server.on("clientError", (err, sock) => {
    try { sock.end("HTTP/1.1 400 Bad Request\r\n\r\n"); } catch {}
  });
  server.listen(PORT, BIND, () => {
    log.info("listening", { bind: BIND, port: PORT, upstream: UPSTREAM });
  });
})();
