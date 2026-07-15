/**
 * lib/store.js — read/write keys.json và usage.jsonl.
 * Atomic write (temp + rename), perms 600.
 *
 * Một sản phẩm của Nguyễn Văn Đạt.
 */
"use strict";

const fs = require("fs");
const fsp = require("fs/promises");
const path = require("path");
const crypto = require("crypto");

const DATA_DIR = process.env.KM_DATA_DIR || "/root/key-manager/data";
const KEYS_FILE = path.join(DATA_DIR, "keys.json");
const USAGE_FILE = path.join(DATA_DIR, "usage.jsonl");
const SECURITY_FILE = path.join(DATA_DIR, "security.json");

async function ensureDir() {
  await fsp.mkdir(DATA_DIR, { recursive: true, mode: 0o700 });
}

async function readJsonSafe(file, fallback) {
  try {
    const raw = await fsp.readFile(file, "utf8");
    return JSON.parse(raw);
  } catch (e) {
    if (e.code === "ENOENT") return fallback;
    throw e;
  }
}

async function writeJsonAtomic(file, obj) {
  await ensureDir();
  const tmp = `${file}.tmp.${process.pid}.${Date.now()}`;
  await fsp.writeFile(tmp, JSON.stringify(obj, null, 2), { mode: 0o600 });
  await fsp.rename(tmp, file);
}

// ── Keys ───────────────────────────────────────────────────

async function readKeys() {
  return readJsonSafe(KEYS_FILE, { keys: [] });
}

async function writeKeys(data) {
  return writeJsonAtomic(KEYS_FILE, data);
}

function hashKey(plainKey) {
  return crypto.createHash("sha256").update(plainKey, "utf8").digest("hex");
}

function generateKey() {
  // 32-char hex (128 bit). Prefix `km_` để phân biệt từ scan.
  const rand = crypto.randomBytes(16).toString("hex");
  return `km_${rand}`;
}

function newKeyId() {
  return `key_${crypto.randomBytes(4).toString("hex")}`;
}

// ── Usage (append-only JSONL) ─────────────────────────────

async function appendUsage(record) {
  await ensureDir();
  const line = JSON.stringify(record) + "\n";
  await fsp.appendFile(USAGE_FILE, line, { mode: 0o600 });
}

async function* iterUsage() {
  // Generator để stream usage records (file có thể to)
  let fh;
  try {
    fh = await fsp.open(USAGE_FILE, "r");
  } catch (e) {
    if (e.code === "ENOENT") return;
    throw e;
  }
  try {
    const stream = fh.createReadStream({ encoding: "utf8" });
    let buf = "";
    for await (const chunk of stream) {
      buf += chunk;
      let idx;
      while ((idx = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, idx).trim();
        buf = buf.slice(idx + 1);
        if (!line) continue;
        try {
          yield JSON.parse(line);
        } catch (_) {
          /* skip malformed */
        }
      }
    }
    if (buf.trim()) {
      try { yield JSON.parse(buf); } catch (_) {}
    }
  } finally {
    await fh.close();
  }
}

// ── Security state (failed login attempts, IP blocks) ─────

async function readSecurity() {
  return readJsonSafe(SECURITY_FILE, { failedLogins: {}, blockedIps: {} });
}

async function writeSecurity(data) {
  return writeJsonAtomic(SECURITY_FILE, data);
}

module.exports = {
  DATA_DIR, KEYS_FILE, USAGE_FILE,
  ensureDir,
  readKeys, writeKeys, hashKey, generateKey, newKeyId,
  appendUsage, iterUsage,
  readSecurity, writeSecurity,
};
