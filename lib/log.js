/**
 * lib/log.js — structured log helper, append to file + console.
 *
 * Một sản phẩm của Nguyễn Văn Đạt.
 */
"use strict";

const fs = require("fs");
const path = require("path");

const LOG_FILE = process.env.KM_LOG_FILE || "/root/key-manager/data/access.log";

function ts() {
  return new Date().toISOString();
}

function write(level, msg, extra) {
  const line = `[${ts()}] [${level}] ${msg}` + (extra ? " " + JSON.stringify(extra) : "");
  console.log(line);
  try {
    fs.mkdirSync(path.dirname(LOG_FILE), { recursive: true, mode: 0o700 });
    fs.appendFileSync(LOG_FILE, line + "\n", { mode: 0o600 });
  } catch (_) {
    /* ignore */
  }
}

module.exports = {
  info: (m, e) => write("INFO", m, e),
  warn: (m, e) => write("WARN", m, e),
  err: (m, e) => write("ERROR", m, e),
  audit: (m, e) => write("AUDIT", m, e),
};
