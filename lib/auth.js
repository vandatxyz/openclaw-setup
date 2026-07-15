/**
 * lib/auth.js — password hash (scrypt), key verify, scope check, rate limit.
 *
 * Một sản phẩm của Nguyễn Văn Đạt.
 */
"use strict";

const crypto = require("crypto");
const { promisify } = require("util");
const scrypt = promisify(crypto.scrypt);

// ── Password hashing (scrypt) ─────────────────────────────

async function hashPassword(plain, saltHex) {
  const salt = saltHex ? Buffer.from(saltHex, "hex") : crypto.randomBytes(16);
  const buf = await scrypt(plain, salt, 64);
  return { salt: salt.toString("hex"), hash: buf.toString("hex") };
}

async function verifyPassword(plain, saltHex, expectedHashHex) {
  const { hash } = await hashPassword(plain, saltHex);
  return crypto.timingSafeEqual(
    Buffer.from(hash, "hex"),
    Buffer.from(expectedHashHex, "hex")
  );
}

// ── Key verification ──────────────────────────────────────

const { hashKey } = require("./store");

/**
 * Verify Authorization header → trả {ok, keyRecord, reason}.
 * Trường hợp lỗi: reason = "missing" | "invalid" | "expired" | "revoked" | "scope".
 */
function verifyKey(headerValue, allKeys, requestedModel) {
  if (!headerValue) return { ok: false, reason: "missing" };
  const m = headerValue.match(/^Bearer\s+(.+)$/);
  if (!m) return { ok: false, reason: "missing" };
  const plain = m[1].trim();
  if (!plain) return { ok: false, reason: "missing" };

  const h = hashKey(plain);
  const rec = allKeys.find(k => k.key_hash === h);
  if (!rec) return { ok: false, reason: "invalid" };
  if (!rec.active) return { ok: false, reason: "revoked" };
  if (rec.expires_at && new Date(rec.expires_at).getTime() < Date.now()) {
    return { ok: false, reason: "expired" };
  }
  if (requestedModel && rec.scope && rec.scope.length > 0 && !rec.scope.includes("*")) {
    const matched = rec.scope.some(s => {
      if (s.endsWith("/*")) return requestedModel.startsWith(s.slice(0, -1));
      return requestedModel === s;
    });
    if (!matched) return { ok: false, reason: "scope" };
  }
  if (requestedModel && rec.scope && rec.scope.length > 0 && !rec.scope.includes("*")) {
    const matched = rec.scope.some(s => {
      if (s.endsWith("/*")) return requestedModel.startsWith(s.slice(0, -1));
      return requestedModel === s;
    });
    if (!matched) return { ok: false, reason: "scope" };
  }
  return { ok: true, keyRecord: rec };
}

// ── Constant-time string compare ──────────────────────────

function safeEqual(a, b) {
  const ba = Buffer.from(a || "", "utf8");
  const bb = Buffer.from(b || "", "utf8");
  if (ba.length !== bb.length) return false;
  return crypto.timingSafeEqual(ba, bb);
}

module.exports = { hashPassword, verifyPassword, verifyKey, safeEqual };
