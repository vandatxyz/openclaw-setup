# Rollback steps

Khi cần revert toàn bộ về trạng thái trước khi triển khai key-manager.

## Quick rollback

```bash
# 1. Stop sidecar
systemctl stop key-manager.service
systemctl disable key-manager.service

# 2. Restore nginx config từ backup
ts=*** danh sách dưới>
tar -xzf /root/backups/before-key-manager-${ts}.tar.gz -C /
nginx -t && nginx -s reload

# 3. Verify
curl -s -o /dev/null -w "%{http_code}\n" http://103.249.116.175:20128/v1/messages -X POST -H "Content-Type: application/json" -d '{}'
# Expected: 401 (nginx hardcoded key vẫn enforce)
```

## Backups location

```
/root/backups/before-key-manager-YYYYMMDD-HHMMSS.tar.gz
```

Liệt kê:

```bash
ls -lt /root/backups/before-key-manager-*.tar.gz
```

## What gets restored

- `/root/bluegreen/nginx/` (source nginx config)
- `/etc/nginx/sites-available/9router.conf`
- `/etc/nginx/conf.d/9router-upstream.conf`
- `/root/secrets/9router-public-key.txt` (key cũ trước khi migrate)

## Verify checklist sau rollback

- `curl http://103.249.116.175:20128/v1/messages` không key → 401
- `curl http://103.249.116.175:20128/v1/messages` với key cũ → 200
- `curl http://127.0.0.1:20128/v1/messages` (Antigravity loopback) → 200
- `curl http://103.249.116.175:20128/dashboard` → 307 redirect
- 9router blue/green container vẫn `Up`
- Antigravity gửi 1 message → log ra Account Kiro nào đó

## Remove key-manager hoàn toàn

```bash
systemctl stop key-manager.service
systemctl disable key-manager.service
rm -f /etc/systemd/system/key-manager.service
rm -rf /root/key-manager
systemctl daemon-reload
```

## Khẩn cấp: open lại không enforce

Nếu Antigravity bị break + chưa kịp rollback đầy đủ:

```bash
# Tạm thời tắt enforce trong nginx
sed -i 's|if ($access_allowed != 1)|if (0)|g' /etc/nginx/sites-available/9router.conf
nginx -s reload
```

Server sẽ open hoàn toàn (như trước khi anh add nginx auth). Cần làm rollback đầy đủ ngay sau đó.
