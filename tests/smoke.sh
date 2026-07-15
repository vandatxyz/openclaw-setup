#!/bin/bash
# tests/smoke.sh — local smoke test cho key-manager.
# Chạy trên VPS sau khi systemd start key-manager.service.
#
# Một sản phẩm của Nguyễn Văn Đạt.
set -e

BASE="${KM_BASE:-http://127.0.0.1:18790}"
ADMIN_USER="${KM_ADMIN_USER:-admin}"
ADMIN_PASS="${KM_ADMIN_PASSWORD:-$(cat /root/secrets/key-manager-admin.txt 2>/dev/null)}"
COOKIE_JAR=$(mktemp)
trap "rm -f $COOKIE_JAR" EXIT

pass() { echo "  ✓ $1"; }
fail() { echo "  ✗ $1"; exit 1; }

echo "=== healthz ==="
code=$(curl -s -o /dev/null -w "%{http_code}" "$BASE/healthz")
[ "$code" = "200" ] && pass "healthz 200" || fail "healthz $code"

echo "=== unauth admin ==="
code=$(curl -s -o /dev/null -w "%{http_code}" "$BASE/admin/api/keys")
[ "$code" = "401" ] && pass "admin/api/keys 401 without session" || fail "expected 401 got $code"

echo "=== bad password ==="
code=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE/admin/api/login" -H "Content-Type: application/json" -d '{"username":"admin","password":"wrong"}')
[ "$code" = "401" ] && pass "bad password 401" || fail "expected 401 got $code"

echo "=== login ok ==="
[ -n "$ADMIN_PASS" ] || fail "KM_ADMIN_PASSWORD chưa set"
code=$(curl -s -c "$COOKIE_JAR" -o /dev/null -w "%{http_code}" -X POST "$BASE/admin/api/login" -H "Content-Type: application/json" -d "{\"username\":\"$ADMIN_USER\",\"password\":\"$ADMIN_PASS\"}")
[ "$code" = "200" ] && pass "login 200" || fail "login $code"

echo "=== list keys (authed) ==="
out=$(curl -s -b "$COOKIE_JAR" "$BASE/admin/api/keys")
echo "$out" | grep -q '"keys"' && pass "list returned keys array" || fail "list bad response: $out"

echo "=== create key ==="
out=$(curl -s -b "$COOKIE_JAR" -X POST "$BASE/admin/api/keys" -H "Content-Type: application/json" -d '{"name":"smoke-test","expires_in_days":1,"scope":["kr/*"]}')
plain=$(echo "$out" | grep -oE '"plain_key":"km_[a-f0-9]+"' | cut -d'"' -f4)
keyid=$(echo "$out" | grep -oE '"id":"key_[a-f0-9]+"' | head -1 | cut -d'"' -f4)
[ -n "$plain" ] && pass "created key id=$keyid plain=km_***...${plain: -4}" || fail "create bad: $out"

echo "=== verify key works on /v1/messages ==="
code=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE/v1/messages" -H "Content-Type: application/json" -H "Authorization: Bearer $plain" -d '{"model":"kr/claude-opus-4.7","max_tokens":3,"messages":[{"role":"user","content":"hi"}]}')
[ "$code" = "200" ] && pass "/v1/messages with key 200" || fail "/v1/messages got $code"

echo "=== verify scope: cx/* should be 401 (key scope=kr/*) ==="
code=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE/v1/messages" -H "Content-Type: application/json" -H "Authorization: Bearer $plain" -d '{"model":"cx/gpt-5.4","max_tokens":3,"messages":[{"role":"user","content":"hi"}]}')
[ "$code" = "401" ] && pass "scope enforcement 401 for cx/*" || fail "scope check got $code"

echo "=== bad key 401 ==="
code=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE/v1/messages" -H "Content-Type: application/json" -H "Authorization: Bearer ***" -d '{"model":"kr/claude-opus-4.7","max_tokens":3,"messages":[{"role":"user","content":"hi"}]}')
[ "$code" = "401" ] && pass "bad key 401" || fail "bad key got $code"

echo "=== revoke key ==="
code=$(curl -s -b "$COOKIE_JAR" -o /dev/null -w "%{http_code}" -X DELETE "$BASE/admin/api/keys/$keyid")
[ "$code" = "200" ] && pass "revoke 200" || fail "revoke $code"

echo "=== revoked key 401 ==="
code=$(curl -s -o /dev/null -w "%{http_code}" -X POST "$BASE/v1/messages" -H "Content-Type: application/json" -H "Authorization: Bearer $plain" -d '{"model":"kr/claude-opus-4.7","max_tokens":3,"messages":[{"role":"user","content":"hi"}]}')
[ "$code" = "401" ] && pass "revoked key blocked" || fail "revoked key got $code"

echo "=== usage endpoint ==="
out=$(curl -s -b "$COOKIE_JAR" "$BASE/admin/api/usage")
echo "$out" | grep -q '"totals"' && pass "usage returned totals" || fail "usage bad: $out"

echo ""
echo "All smoke tests passed ✅"
