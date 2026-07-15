# Heartbeat checklist

## 🟢 Server monitoring (passive — automated)

**Status**: Cron `008757d0-...` chạy mỗi 30p → isolated agent chạy `server-monitor.sh` → gửi status về Telegram. Tự động hoàn toàn, em không can thiệp.

Nếu trong heartbeat lẻ cần check tận nơi:
1. `docker ps` — container restart bất thường?
2. RSS spike (>1200 MB), host RAM <500 MB → báo anh

## Notes

- Nếu anh muốn tắt monitoring → `cron action=update enabled=false jobId=008757d0-...`
- Cron CSV `9d01e9c2-...` đã xoá từ 29/5; chỉ còn `008757d0-...`
