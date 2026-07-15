# key-9router-manager

Sidecar service quản lý API key cho 9router proxy chạy tại VPS, hỗ trợ thời hạn sử dụng (expiry), scope theo prefix model, và một UI admin nhỏ.

## Mục tiêu

Hiện tại `/v1/*`, `/api/v1/*`, `/codex/*` của 9router được nginx bảo vệ bằng **đúng 1 key hardcode** trong file config. Nhược điểm:

- Không revoke từng key riêng lẻ
- Không expire tự động
- Phải edit nginx + reload mỗi khi đổi key
- Không track ai dùng key bao nhiêu

Project này thay phần check key trong nginx bằng `auth_request` gọi sang một sidecar Node.js. Sidecar quản lý nhiều key, expire, scope, và có UI nhỏ.

## Architecture

```
Public client ──▶ nginx :20128 ──▶ 9router (blue/green)
                      │
                      └─ auth_request /__auth_check ──▶ key-manager :18790
                                                         │
                                                         └─ keys.json (perms 600)
```

- nginx whitelist 127.0.0.1, ::1, docker bridges (172.17/18/19) ⇒ Antigravity và monitoring không bị ảnh hưởng.
- Public traffic phải có `Authorization: Bearer <key>` được key-manager xác nhận chưa expire + còn active.

## Tính năng v1

- Quản lý nhiều key: id, name, hash (sha256, không lưu plain), created_at, expires_at, last_used_at, use_count, scope, active.
- Auto-expire: trả 401 ngay khi `now > expires_at`, không cần cron.
- Scope filter: hạn chế key chỉ gọi được model có prefix nhất định (`kr/*`, `cx/*`, `ds/*`, `xai/*`, `*`).
- UI admin: form add key, table list, button revoke; HTTP Basic Auth bằng password trong env.
- CLI helper: `keys add`, `keys list`, `keys revoke` (gọi REST nội bộ).

## Tính năng v2 (sau)

- Rotate (deprecate cũ + tạo mới với grace period).
- Per-key rate limit.
- Usage chart.
- Webhook khi sắp hết hạn.

## Stack

- Node.js (built-in `http`, `crypto`, `fs.promises`); không thêm dependencies bên ngoài cho v1.
- Storage: `keys.json` flat file, perms 600.
- Systemd unit để auto-start.
- Nginx config: bổ sung `auth_request` ở mỗi location bảo vệ.

## File layout dự kiến

```
key-9router-manager/
├── README.md
├── ROLLBACK.md
├── package.json
├── server.js              # main service (~250 lines)
├── lib/
│   ├── store.js           # keys.json read/write
│   ├── auth.js            # hash + verify + scope check
│   └── log.js             # access log
├── public/
│   └── index.html         # admin UI (vanilla JS, tiếng Việt)
├── cli/
│   └── keys               # CLI wrapper
├── deploy/
│   ├── key-manager.service           # systemd unit
│   └── 9router.conf.template         # nginx template với auth_request
└── tests/
    └── smoke.sh           # smoke test
```

## Endpoints

### Internal (nginx auth_request)

| Method | Path | Mô tả |
|---|---|---|
| GET | `/auth/check` | Header `X-Original-URI` + `Authorization` → trả 200/401 |

### Admin (Basic Auth)

| Method | Path | Mô tả |
|---|---|---|
| GET | `/admin` | UI HTML |
| GET | `/admin/keys` | List keys (mask token, chỉ hiện last 4) |
| POST | `/admin/keys` | Tạo key mới `{name, expires_in_days, scope}` → trả `{id, plain_key}` 1 lần duy nhất |
| DELETE | `/admin/keys/:id` | Revoke (soft) |

## Deploy plan

1. Backup `/root/bluegreen/nginx/`, `/etc/nginx/`, `/root/secrets/`.
2. Clone repo về `/root/key-manager/` trên VPS.
3. Migrate key cũ `bf14` từ nginx vào `keys.json` (name=`legacy-bf14`, scope=`*`, không expire).
4. `systemctl enable --now key-manager.service`.
5. Update nginx config sang dùng `auth_request`.
6. `nginx -t && nginx -s reload`.
7. Smoke test 9 endpoint + dashboard.

## Rollback

Xem `ROLLBACK.md`. Tóm tắt: `tar -xzf backup.tar.gz -C /` + `systemctl stop key-manager` + `nginx -s reload`.
