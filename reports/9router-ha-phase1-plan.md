# 9router HA Phase 1 — Blue/Green với UI Switch

## Mục tiêu

- Zero-downtime deploy: build image mới → recreate container standby → bấm UI switch → traffic đổi sang green
- Rollback ngay lập tức khi có sự cố (1 click UI)
- Giữ nguyên port public 20128 cho user (không đổi endpoint URL)
- 9router-mitm (port 443) **giữ nguyên**, không qua nginx

## Topology

```
┌─────────────────────────────────────────────────────────────┐
│ Public                                                      │
├─────────────────────────────────────────────────────────────┤
│ User → :20128 (host) → nginx → upstream router_backend ─┐  │
│                                                          │  │
│ User → :443 (host) → 9router-mitm container              │  │
└──────────────────────────────────────────────────────────┼──┘
                                                           │
┌──────────────────────────────────────────────────────────┼──┐
│ Internal (127.0.0.1 only, không expose ra ngoài)         │  │
├──────────────────────────────────────────────────────────┼──┤
│ 127.0.0.1:20131 ← container 9router-blue   (image :blue) │  │
│ 127.0.0.1:20132 ← container 9router-green  (image :green)│  │
│           (chỉ 1 trong 2 active, kia là standby)         │  │
└──────────────────────────────────────────────────────────┘
```

**Shared:**
- volume `9router-data` mount cả 2 → SQLite + cert/MITM dùng chung
- 9router-mitm gọi `host.docker.internal:20128` → nginx → instance active

## Mechanism switch

Vì nginx chạy trên host, container không có quyền `nginx -s reload` trực tiếp. Em dùng **state marker + host watcher**:

```
1. UI bấm "Switch to green" 
   → POST /api/admin/ha/switch {target:"green"}
   → ghi /app/data/ha/active.txt = "green"

2. Host daemon `9router-ha-watcher`:
   → inotifywait trên /var/lib/docker/volumes/9router_custom_9router-data/_data/ha/active.txt
   → khi đổi: rewrite /etc/nginx/upstreams.d/9router-active.conf từ template
   → nginx -t && nginx -s reload (hot reload, ~50ms downtime)
   → log /var/log/9router-ha.log

3. UI poll /api/admin/ha/state (1s/lần) thấy active đã đổi → confirm
```

## Files cần tạo / sửa

### Trong source 9router (branch `perf/concurrency-phase1`)

| File | Action | Mục đích |
|---|---|---|
| `src/app/api/health/route.js` | NEW | GET trả {ok, instance, uptime, db, time} cho nginx health check + UI |
| `src/app/api/admin/ha/state/route.js` | NEW | GET state hiện tại (active, standby, instance self, health 2 con) |
| `src/app/api/admin/ha/switch/route.js` | NEW | POST switch active sang target |
| `src/app/admin/ha/page.jsx` | NEW | UI có 2 card (blue/green), nút Switch, status badge |
| `src/lib/ha.js` | NEW | helpers đọc/ghi marker file, detect instance từ env `INSTANCE_NAME` |
| `src/components/Sidebar.jsx` | EDIT | Thêm link "HA Switch" |

### Compose

| File | Action |
|---|---|
| `docker-compose.mitm.yml` | EDIT: thêm 9router-blue, 9router-green, bind 127.0.0.1:20131/20132, mỗi con có `INSTANCE_NAME=blue/green` env |

```yaml
services:
  9router-blue:
    image: vandatxyz/9router:blue
    container_name: 9router-blue
    restart: unless-stopped
    ports: ["127.0.0.1:20131:20128"]
    environment:
      INSTANCE_NAME: blue
      DATA_DIR: /app/data
      # ... rest same as cũ
    volumes: [9router-data:/app/data]
    
  9router-green:
    image: vandatxyz/9router:green  
    container_name: 9router-green
    restart: unless-stopped
    ports: ["127.0.0.1:20132:20128"]
    environment:
      INSTANCE_NAME: green
      # ... same
    volumes: [9router-data:/app/data]

  9router-mitm:
    # giữ nguyên, gọi host.docker.internal:20128 (qua nginx) cũng OK
```

### Host

| File | Action |
|---|---|
| `/etc/nginx/sites-available/9router.conf` | NEW: listen 20128, proxy_pass http://router_backend, SSE-friendly settings |
| `/etc/nginx/upstreams.d/9router-blue.conf` | NEW: `server 127.0.0.1:20131;` |
| `/etc/nginx/upstreams.d/9router-green.conf` | NEW: `server 127.0.0.1:20132;` |
| `/etc/nginx/upstreams.d/9router-active.conf` | NEW: symlink → blue (default) |
| `/usr/local/bin/9router-ha-watcher.sh` | NEW: inotifywait loop, reload nginx |
| `/etc/systemd/system/9router-ha-watcher.service` | NEW: systemd unit |

## nginx config skeleton

```nginx
upstream router_backend {
    include /etc/nginx/upstreams.d/9router-active.conf;
    keepalive 32;
}

server {
    listen 20128;
    server_name _;

    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    # SSE-friendly
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 600s;
    proxy_send_timeout 600s;
    chunked_transfer_encoding on;

    client_max_body_size 50m;

    location / {
        proxy_pass http://router_backend;
    }

    location = /api/health {
        proxy_pass http://router_backend/api/health;
        access_log off;
    }
}
```

## Migration plan

```
Step A — Build images (no service impact)
  - Tag image hiện tại :blue
  - Tag image phase1 sẵn có :green (đã có)

Step B — Tạo source code support (no service impact)
  - Thêm /api/health, /api/admin/ha/*, UI page
  - Build lại :green với code mới

Step C — Setup nginx + watcher (no service impact, chuẩn bị thôi)
  - Tạo nginx config nhưng KHÔNG enable yet
  - Tạo systemd watcher, enable nhưng nginx chưa active

Step D — Switch traffic (~10s downtime)
  - docker compose down 9router (container cũ)
  - docker compose up -d 9router-blue 9router-green (2 con mới)
  - nginx -s reload với config mới
  - Validate: curl http://localhost:20128/api/health

Step E — Verify
  - Test chat từ user thật
  - Đợi 10 phút monitor không có lỗi
  - Test switch UI: green → blue → green

Step F — Rollback plan (nếu có sự cố)
  - docker compose down 9router-blue 9router-green
  - docker compose up -d 9router (image cũ, port 20128 bind trực tiếp)
  - nginx site disable
  - Total rollback: ~30s
```

## Câu hỏi mở (em đề xuất default)

1. **HA UI có cần auth không?** → Em đề xuất chỉ admin (check session cookie). Public không thấy được.
2. **Khi switch, có cần graceful drain standby không?** → Phase 1: không (chỉ là switch upstream, không kill container). Phase 2 thêm drain.
3. **Khởi động ban đầu**: blue active, green standby? → Yes default
4. **Auto-failover** (blue chết, nginx tự switch sang green)? → Phase 2. Phase 1 chỉ manual.

## Risk & mitigation

| Risk | Mitigation |
|---|---|
| 2 container ghi cùng `data.sqlite` | WAL mode chịu được. Cache invalidate cross-process: chấp nhận lệch tối đa 3s |
| nginx -t fail → reload không chạy | Watcher chỉ reload khi `nginx -t` pass; rollback symlink nếu fail |
| Watcher service chết | systemd auto-restart. Có log rõ. Manual fallback: edit symlink + reload tay |
| MITM gọi qua nginx tăng latency | Nhỏ (~1ms). Nếu cần tối ưu: MITM gọi thẳng container active qua docker network |
| inotifywait không có sẵn | apt install inotify-tools |

## Effort ước lượng

- Source code (health + HA API + UI): **~30 phút**
- Compose + nginx config + watcher script: **~20 phút**  
- Build + smoke test: **~10 phút**
- Migration thực tế (Step D + E): **~10 phút**

Tổng: **~70-80 phút** từ giờ đến khi traffic chạy qua nginx.

---

REPORT_DONE: /root/.openclaw/workspace/reports/9router-ha-phase1-plan.md
