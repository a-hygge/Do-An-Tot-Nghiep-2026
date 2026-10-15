#!/usr/bin/env bash
set -euo pipefail

# Triển khai VietCuE Voicebot lên EC2 từ máy local (Git Bash) tại gốc repo.

EC2_KEY="${EC2_KEY:-E:/Do-an-2026/ec2-config/sonktx001-sg.pem}"
EC2_CONFIG="${EC2_CONFIG:-E:/Do-an-2026/ec2-config/config.json}"
EC2_USER="${EC2_USER:-ubuntu}"
REMOTE_DIR="${REMOTE_DIR:-/home/ubuntu/voicebot}"
ENV_FILE="${ENV_FILE:-deploy/.env.production}"
PUBLIC_URL="${PUBLIC_URL-https://voicebot.sonktx.io.vn}"

if [ ! -f "$ENV_FILE" ]; then
  echo "Lỗi: Không tìm thấy tệp môi trường '$ENV_FILE'." >&2
  echo "Hãy tạo tệp này bằng cách sao chép '.env.example' thành '$ENV_FILE', điền đủ biến production (APP_ENV=production, MAILER=resend, JWT_SECRET, POSTGRES_PASSWORD, TUNNEL_TOKEN, ...)." >&2
  exit 1
fi

if [ ! -f "$EC2_KEY" ]; then
  echo "Lỗi: Không tìm thấy khoá SSH '$EC2_KEY'." >&2
  exit 1
fi

if [ -z "${EC2_HOST:-}" ]; then
  if [ ! -f "$EC2_CONFIG" ]; then
    echo "Lỗi: Chưa đặt EC2_HOST và không tìm thấy '$EC2_CONFIG'." >&2
    exit 1
  fi
  PYTHON_BIN="$(command -v python || command -v python3 || true)"
  if [ -z "$PYTHON_BIN" ]; then
    echo "Lỗi: Không tìm thấy python để đọc EC2_HOST từ '$EC2_CONFIG'." >&2
    exit 1
  fi
  EC2_HOST="$("$PYTHON_BIN" -c "import json, sys; print(json.load(open(sys.argv[1], encoding='utf-8'))['host'])" "$EC2_CONFIG" | tr -d '\r\n')"
fi

if [ -z "$EC2_HOST" ]; then
  echo "Lỗi: EC2_HOST rỗng." >&2
  exit 1
fi

# 1. Cảnh báo nếu có thay đổi chưa commit trong backend/ hoặc compose
if [ -n "$(git status --porcelain -- backend/ docker-compose.yml docker-compose.dev.yml)" ]; then
  echo "CẢNH BÁO: Có thay đổi chưa commit trong backend/ hoặc tệp docker-compose." >&2
  echo "Lưu ý: git archive chỉ đóng gói mã tại HEAD, không bao gồm thay đổi chưa commit." >&2
fi

SSH_OPTS=(-i "$EC2_KEY" -o BatchMode=yes -o StrictHostKeyChecking=accept-new)

# 2. Đóng gói HEAD và tải lên server
ARCHIVE_TMP="$(mktemp /tmp/voicebot-XXXXXX.tgz)"
trap 'rm -f "$ARCHIVE_TMP"' EXIT

echo "==> Đóng gói HEAD (docker-compose.yml, backend/)"
git archive --format=tar HEAD docker-compose.yml backend | gzip -c > "$ARCHIVE_TMP"

echo "==> Tải gói mã nguồn lên ${EC2_USER}@${EC2_HOST}:/tmp/voicebot.tgz"
scp "${SSH_OPTS[@]}" "$ARCHIVE_TMP" "${EC2_USER}@${EC2_HOST}:/tmp/voicebot.tgz"

# 3. Tải tệp môi trường lên server (không bao giờ in nội dung)
echo "==> Tải tệp cấu hình môi trường lên ${REMOTE_DIR}/.env.new"
scp "${SSH_OPTS[@]}" "$ENV_FILE" "${EC2_USER}@${EC2_HOST}:${REMOTE_DIR}/.env.new"

# 4 & 5. Giải nén, dựng stack và kiểm tra /health nội bộ
echo "==> Triển khai Docker Compose và kiểm tra sức khoẻ nội bộ"
ssh "${SSH_OPTS[@]}" "${EC2_USER}@${EC2_HOST}" bash -s -- "$REMOTE_DIR" <<'EOF'
set -euo pipefail
remote_dir="$1"
mkdir -p "$remote_dir"
cd "$remote_dir"
tar -xzf /tmp/voicebot.tgz -C "$remote_dir"
rm -f /tmp/voicebot.tgz
sed -i 's/\r$//' .env.new
mv .env.new .env
chmod 600 .env
docker compose up -d --build --wait
docker compose ps
docker compose exec -T backend python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health').read())"
EOF

# 6. Kiểm tra công khai qua Cloudflare Tunnel
if [ -n "$PUBLIC_URL" ]; then
  echo "==> Kiểm tra công khai: ${PUBLIC_URL}/health"
  curl -fsS "${PUBLIC_URL}/health"
  echo
fi
