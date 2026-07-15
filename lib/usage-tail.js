/**
 * lib/usage-tail.js — đọc docker logs 9router-blue/green real-time, parse [USAGE]
 * và map sang key_id qua nginx access log (timestamp matching).
 *
 * Phiên bản v1: đơn giản, dùng X-Key-Id header inject từ nginx.
 *  - Nginx auth_request → key-manager trả 200 + header `X-Key-Id`
 *  - Nginx forward request kèm header `X-Km-Key-Id` tới 9router
 *  - 9router không biết về header, log ra `[USAGE] in=N out=N` không có key
 *  - key-manager subscribe /api/v1/usage event → match qua request_id (nếu 9router có)
 *
 * NHƯNG 9router KHÔNG log request_id song song với key. Cách đơn giản hơn:
 * Nginx log với fields tùy chỉnh: $http_x_km_key_id $upstream_response_time
 * Sau response, nginx có $bytes_sent → ước lượng output (không chính xác cho streaming).
 *
 * Cách chính xác nhất: proxy mode (key-manager đứng giữa). Nhưng phức tạp với SSE.
 * v1: dùng cách "best effort" — track per-key request count + bytes.
 *      Khi cần usage chính xác hơn, đọc 9router DB usageDaily (đã có sẵn!).
 *
 * 9router DB có bảng `usageDaily` với fields: connection_id, model, in_tokens, out_tokens, ...
 * → key-manager có thể đọc đó nếu có `X-Connection-Id` mapping. Nhưng 9router không
 *   biết về key của ta.
 *
 * → v1 quyết định: chỉ track per-key request count + last_used_at (tăng counter trong
 *   key-manager mỗi lần verifyKey ok). Token count để v2.
 */
"use strict";

// Empty for v1 - tracking is done inline in server.js when verifyKey() succeeds.
module.exports = {};
