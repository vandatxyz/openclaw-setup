#!/usr/bin/env node
/**
 * scripts/setup-admin-pass.js — sinh hash scrypt cho admin password.
 *
 * Cách dùng:
 *   node scripts/setup-admin-pass.js '<password>'
 *
 * Output: 2 dòng KM_ADMIN_PASS_HASH= và KM_ADMIN_PASS_SALT= để paste vào .env.
 */
"use strict";
const { hashPassword } = require("../lib/auth");

(async () => {
  const pass = process.argv[2];
  if (!pass) {
    console.error("Usage: node scripts/setup-admin-pass.js '<password>'");
    process.exit(2);
  }
  const { salt, hash } = await hashPassword(pass);
  console.log(`KM_ADMIN_PASS_SALT=${salt}`);
  console.log(`KM_ADMIN_PASS_HASH=${hash}`);
})();
