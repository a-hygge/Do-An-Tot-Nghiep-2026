# Plan 7 — Deploy lên EC2 (G0/G4 phần hạ tầng)

Spec: `docs/superpowers/specs/2026-12-01-accounts-memory-design.md` mục 7. Server: EC2 t3.small riêng cho voicebot (Ubuntu 24.04, 2 GB RAM, **chưa có Docker, chưa có swap**, thư mục `/home/ubuntu` trống), SSH bằng khoá `E:\Do-an-2026\ec2-config\sonktx001.pem`, host trong `E:\Do-an-2026\ec2-config\config.json`. Ra Internet qua Cloudflare Tunnel (container `cloudflared`), hostname `voicebot.sonktx.io.vn` → `http://backend:8000`. Không mở port nào ra ngoài.

Plan này chỉ viết **tệp** (compose production, script bootstrap, script ship, tài liệu). Việc chạy lên server do Claude thực hiện, **người thực thi KHÔNG ssh vào server**.

## Quy tắc chung

- Không sửa `docs/`, không in hay commit `.env`, `ec2-config/`, `android/local.properties`.
- Script shell dùng `#!/usr/bin/env bash`, `set -euo pipefail`, chạy được trong Git Bash trên Windows (phần chạy trên server là bash Ubuntu). Kiểm tra cú pháp bằng `bash -n`. Không cần chạy thật.
- Một commit mỗi task. Gặp điều bất ngờ thì DỪNG và báo.

## Task 1 — `docker-compose.yml` production

Tạo `docker-compose.yml` ở gốc repo (cạnh `docker-compose.dev.yml`), `name: voicebot`:

- `postgres`: `postgres:16-alpine`; `POSTGRES_USER=voicebot`, `POSTGRES_DB=voicebot`, `POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?đặt POSTGRES_PASSWORD trong .env}`; volume `postgres_data`; **không** publish port; `mem_limit: 256m`; healthcheck `pg_isready` như bản dev; `restart: unless-stopped`.
- `qdrant`: `qdrant/qdrant:v1.17.0`; volume `qdrant_data:/qdrant/storage`; không publish port; `mem_limit: 256m`; healthcheck như bản dev; `restart: unless-stopped`.
- `indexer`: build `./backend`, `command: ["python", "-m", "app.indexer"]`, `env_file: .env`, environment `QDRANT_URL: http://qdrant:6333`, `DATABASE_URL: postgresql+asyncpg://voicebot:${POSTGRES_PASSWORD}@postgres:5432/voicebot`; `depends_on` qdrant healthy; `restart: "no"`; `mem_limit: 384m`.
- `backend`: build `./backend`, `env_file: .env`, environment như indexer; **không** publish port; `depends_on` postgres healthy + indexer `service_completed_successfully`; healthcheck như bản dev; `restart: unless-stopped`; `mem_limit: 384m`.
- `cloudflared`: `cloudflare/cloudflared:2025.11.1` (nếu tag không tồn tại khi build thì dùng `cloudflare/cloudflared:latest` và nói rõ trong báo cáo); `command: tunnel --no-autoupdate run`; `environment: TUNNEL_TOKEN: ${TUNNEL_TOKEN:?đặt TUNNEL_TOKEN trong .env}`; `depends_on: backend: condition: service_healthy`; `restart: unless-stopped`; `mem_limit: 128m`.
- Mọi service dùng log driver `json-file` với `max-size: "10m"`, `max-file: "3"` (dùng YAML anchor `x-logging`).
- `volumes: postgres_data, qdrant_data`.

Kiểm tra: `docker compose -f docker-compose.yml config -q` phải chạy được khi đặt tạm `POSTGRES_PASSWORD=x TUNNEL_TOKEN=x` (đặt ở biến môi trường của lệnh, không ghi vào tệp). Thêm `POSTGRES_PASSWORD=` (kèm chú thích "chỉ production") vào `.env.example` cạnh `TUNNEL_TOKEN=`.

Commit: `feat(deploy): docker-compose production có cloudflared`.

## Task 2 — Script bootstrap server

Tạo `deploy/bootstrap.sh` — chạy **trên server** (qua `ssh ... 'bash -s' < deploy/bootstrap.sh`), idempotent (chạy lại không hỏng):

1. Nếu chưa có swap: tạo `/swapfile` 2 GB (`fallocate -l 2G`), `chmod 600`, `mkswap`, `swapon`, thêm vào `/etc/fstab` nếu chưa có; đặt `vm.swappiness=10` trong `/etc/sysctl.d/99-voicebot.conf` và `sysctl --system`.
2. Cài Docker nếu chưa có: `sudo apt-get update`, `sudo apt-get install -y docker.io docker-compose-v2` (Ubuntu 24.04); `sudo systemctl enable --now docker`; `sudo usermod -aG docker ubuntu`.
3. Tạo thư mục `/home/ubuntu/voicebot` (chủ sở hữu ubuntu).
4. Cuối cùng in: phiên bản docker, `docker compose version`, `free -m`, `swapon --show`.

Dùng `sudo -n` ở mọi lệnh cần quyền (không hỏi mật khẩu). Commit: `feat(deploy): script bootstrap server (swap, docker)`.

## Task 3 — Script ship + tài liệu

Tạo `deploy/ship.sh` — chạy **trên máy local** (Git Bash) từ gốc repo:

- Biến (có mặc định, ghi đè được bằng biến môi trường): `EC2_KEY` mặc định `E:/Do-an-2026/ec2-config/sonktx001.pem`; `EC2_HOST` mặc định đọc từ `E:/Do-an-2026/ec2-config/config.json` trường `host` bằng `python -c`; `EC2_USER=ubuntu`; `REMOTE_DIR=/home/ubuntu/voicebot`; `ENV_FILE` mặc định `deploy/.env.production` (tệp này **gitignored**, do người dùng/Claude tạo; script từ chối chạy nếu không tồn tại và nhắc cách tạo).
- Các bước: (1) kiểm tra `git status` sạch cho thư mục `backend/` và các tệp compose (cảnh báo nhưng không chặn nếu bẩn); (2) `git archive --format=tar HEAD docker-compose.yml backend` → nén gzip → `scp` lên `/tmp/voicebot.tgz`; (3) `scp "$ENV_FILE"` thành `$REMOTE_DIR/.env.new`; (4) ssh: giải nén vào `$REMOTE_DIR` (ghi đè mã, KHÔNG xoá volume/`.env`), `mv .env.new .env && chmod 600 .env`, `docker compose up -d --build --wait`, in `docker compose ps`; (5) kiểm tra `docker compose exec -T backend python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health').read())"`; (6) nếu có biến `PUBLIC_URL` (mặc định `https://voicebot.sonktx.io.vn`) thì `curl -fsS "$PUBLIC_URL/health"` và in kết quả. Dùng `ssh -i "$EC2_KEY" -o BatchMode=yes -o StrictHostKeyChecking=accept-new`. Không bao giờ in nội dung `.env`.
- Tạo `deploy/README.md` (tiếng Việt, ngắn): sơ đồ (Android → Cloudflare → cloudflared → backend → Postgres/Qdrant → Gemini), thứ tự lần đầu (tạo tunnel → `bootstrap.sh` → tạo `deploy/.env.production` từ `.env.example` với `APP_ENV=production`, `MAILER=resend`, mật khẩu/ khoá mới → `ship.sh`), các lệnh vận hành hữu ích (xem log `docker compose logs -f backend`, `docker stats --no-stream`, `pg_dump` thủ công, cập nhật = chạy lại `ship.sh`), và mục khắc phục sự cố ngắn.
- Thêm vào `.gitignore`: `deploy/.env.production`.

Kiểm tra `bash -n deploy/ship.sh deploy/bootstrap.sh`. Commit: `feat(deploy): script ship và tài liệu deploy`.

## Task 4 — Chạy thật (Claude làm, không giao agy)

1. Chạy `bootstrap.sh` trên server.
2. Người dùng tạo Cloudflare Tunnel, lưu token vào `E:\Do-an-2026\ec2-config\tunnel_token.txt`, thêm public hostname `voicebot.sonktx.io.vn` → `http://backend:8000`.
3. Claude dựng `deploy/.env.production` (khoá mới `JWT_SECRET`, `POSTGRES_PASSWORD`; chép `GEMINI_API_KEY`, `RESEND_API_KEY`, `GOOGLE_WEB_CLIENT_ID`, `MAIL_FROM` từ `.env` local; `APP_ENV=production`, `MAILER=resend`; `TUNNEL_TOKEN` từ tệp token) rồi chạy `ship.sh`.
4. Kiểm tra: `https://voicebot.sonktx.io.vn/health`, `docker stats`, đăng ký/đăng nhập thật, WebSocket qua domain.
5. Build APK release (`API_BASE_URL=https://voicebot.sonktx.io.vn`), cài lên điện thoại, thử nói chuyện qua mạng thật, đo độ trễ.
