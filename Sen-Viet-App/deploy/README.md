# Triển khai VietCuE Voicebot lên EC2

Hạ tầng chạy trên EC2 `t3.small` (Ubuntu 24.04, 2 GB RAM + 2 GB swap) qua Docker Compose, không mở port ra ngoài; toàn bộ lưu lượng đi qua Cloudflare Tunnel (`voicebot.sonktx.io.vn`).

## Kiến trúc mạng

```text
Android App
   │ HTTPS / WSS (voicebot.sonktx.io.vn)
   ▼
Cloudflare Edge
   │ Cloudflare Tunnel
   ▼
cloudflared (container)
   │ http://backend:8000 (mạng nội bộ Docker)
   ▼
backend (FastAPI + Alembic + Uvicorn)
   ├──► Postgres 16 (tài khoản, lịch sử, ghi nhớ)
   ├──► Qdrant (RAG văn hoá Việt Nam)
   └──► Gemini Live API (nhận dạng, trả lời giọng nói)
```

## Triển khai lần đầu

1. **Tạo Cloudflare Tunnel**
   - Trong Cloudflare Zero Trust, tạo tunnel mới và lấy `TUNNEL_TOKEN`.
   - Thêm Public Hostname: `voicebot.sonktx.io.vn` trỏ về `http://backend:8000`.

2. **Bootstrap server EC2** (chạy một lần từ Git Bash; có thể chạy lại an toàn):
   ```bash
   ssh -i E:/Do-an-2026/ec2-config/sonktx001-sg.pem ubuntu@<EC2_HOST> 'bash -s' < deploy/bootstrap.sh
   ```
   Script sẽ tạo swap 2 GB (`vm.swappiness=10`), cài `docker.io` và `docker-compose-v2`, thêm user `ubuntu` vào nhóm `docker`, và tạo `/home/ubuntu/voicebot`.

3. **Tạo tệp môi trường production** (không commit, đã nằm trong `.gitignore`):
   - Sao chép `.env.example` thành `deploy/.env.production`.
   - Đặt `APP_ENV=production` và `MAILER=resend`.
   - Tạo mới `JWT_SECRET` (chuỗi ngẫu nhiên ≥ 32 ký tự) và `POSTGRES_PASSWORD`.
   - Điền `GEMINI_API_KEY`, `RESEND_API_KEY`, `MAIL_FROM`, `GOOGLE_WEB_CLIENT_ID`, và `TUNNEL_TOKEN`.

4. **Triển khai từ máy local** (chạy tại gốc repo bằng Git Bash):
   ```bash
   bash deploy/ship.sh
   ```
   Các biến có thể ghi đè qua môi trường: `EC2_KEY`, `EC2_HOST`, `EC2_USER`, `REMOTE_DIR`, `ENV_FILE`, `PUBLIC_URL`.

## Vận hành thường ngày

Các lệnh sau chạy trên server tại `/home/ubuntu/voicebot`:

- **Xem trạng thái container:**
  ```bash
  docker compose ps
  ```
- **Xem log backend (hoặc `cloudflared`, `postgres`, `qdrant`):**
  ```bash
  docker compose logs -f backend
  ```
- **Theo dõi RAM/CPU:**
  ```bash
  docker stats --no-stream
  ```
- **Sao lưu Postgres thủ công (`pg_dump`):**
  ```bash
  docker compose exec -T postgres pg_dump -U voicebot voicebot > backup-$(date +%F).sql
  ```
- **Cập nhật phiên bản mới:** commit thay đổi lên git, sau đó chạy lại `bash deploy/ship.sh` từ máy local. Dữ liệu volume (`postgres_data`, `qdrant_data`) được giữ nguyên.

## Khắc phục sự cố nhanh

- **Backend thoát ngay khi khởi động:** chạy `docker compose logs backend`. Nguyên nhân thường gặp là đặt `APP_ENV=production` cùng `MAILER=console` (chốt an toàn sẽ từ chối khởi động), thiếu `JWT_SECRET`/`POSTGRES_PASSWORD`, hoặc migration Alembic lỗi.
- **`curl https://voicebot.sonktx.io.vn/health` lỗi 502/503 hoặc timeout:** kiểm tra `docker compose logs cloudflared` xem `TUNNEL_TOKEN` có hợp lệ và Public Hostname đã trỏ đúng `http://backend:8000` chưa, đồng thời xác nhận `backend` đang ở trạng thái `healthy`.
- **Lỗi quyền Docker (`permission denied` với `/var/run/docker.sock`) ngay sau `bootstrap.sh`:** nhóm `docker` chỉ có hiệu lực ở phiên SSH mới; mở phiên SSH mới hoặc chạy lại `ship.sh`.
- **Mã trên server không có sửa đổi mới nhất:** `ship.sh` dùng `git archive HEAD`, nên chỉ đóng gói các thay đổi đã được commit.
- **Thiếu RAM khi build:** kiểm tra `free -m` và `swapon --show` đảm bảo swap 2 GB đang bật; giới hạn bộ nhớ các container đã được cấu hình trong `docker-compose.yml`.
