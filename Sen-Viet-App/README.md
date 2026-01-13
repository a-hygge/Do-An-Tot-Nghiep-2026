# VietCuE Voicebot

Voice bot Android hỏi đáp văn hoá, lịch sử, pháp luật Việt Nam theo thời gian thực: `gemini-3.8-live` + RAG trên kho VietCuE (Qdrant).

- Đặc tả: [docs/superpowers/specs/2026-11-30-voicebot-design.md](docs/superpowers/specs/2026-11-30-voicebot-design.md)
- Kế hoạch: [docs/superpowers/plans/](docs/superpowers/plans/)

## Chạy backend ở máy local

```bash
cp .env.example .env        # điền GEMINI_API_KEY, APP_TOKEN
docker compose -f docker-compose.dev.yml up -d --build
curl localhost:8000/health
```

Test: `cd backend && python -m venv .venv && .venv/Scripts/python -m pip install -e ".[dev,client]" && .venv/Scripts/python -m pytest`

## Tài khoản và đăng nhập (dev)

Ở local, `MAILER=console`: mã OTP được **in ra log backend** thay vì gửi email.

```bash
curl -X POST localhost:8000/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"ban@example.com","password":"mat-khau-1","display_name":"Bạn"}'
docker compose -f docker-compose.dev.yml logs backend --no-log-prefix | grep otp_console | tail -1   # lấy "code"
curl -X POST localhost:8000/auth/verify-email -H 'Content-Type: application/json' \
  -d '{"email":"ban@example.com","code":"<MÃ 6 SỐ>"}'
```

Thử nói chuyện bằng mic laptop (đeo tai nghe):
`cd backend && .venv/Scripts/python -X utf8 scripts/mic_client.py --email ban@example.com --password mat-khau-1`

Test backend cần Postgres: `docker compose -f docker-compose.dev.yml up -d postgres --wait`, rồi `cd backend && .venv/Scripts/python -m pytest`.

## Lịch sử hội thoại

Mỗi phiên nói chuyện trên `/ws/voice` được tự động lưu transcript (chỉ chữ, không lưu âm thanh) theo tài khoản đang đăng nhập. Lỗi DB không làm gián đoạn phiên nói chuyện — backend chỉ ghi log `history_*_failed` (không log nội dung transcript).

Các endpoint REST (yêu cầu header `Authorization: Bearer <access token>`; truy cập hoặc xoá cuộc trò chuyện của tài khoản khác nhận `404` / `not_found`):

- `GET /conversations?limit=20&before=<started_at ISO>` — danh sách cuộc trò chuyện của tài khoản (mới nhất trước, bỏ qua cuộc rỗng)
- `GET /conversations/{id}` — chi tiết cuộc trò chuyện và các tin nhắn theo thứ tự
- `DELETE /conversations/{id}` — xoá cuộc trò chuyện và toàn bộ tin nhắn của nó (`204`)

Tạo nhanh (hoặc đặt lại mật khẩu) một tài khoản dev đã xác minh mà không cần OTP qua email (chạy từ thư mục `backend`):

```bash
DATABASE_URL=postgresql+asyncpg://voicebot:voicebot@localhost:5433/voicebot \
PYTHONPATH=. .venv/Scripts/python scripts/make_dev_user.py EMAIL MẬT_KHẨU [TÊN]
```

## Ghi nhớ cá nhân hoá

Khi mở phiên `/ws/voice`, backend nạp tối đa 100 ghi nhớ mới nhất của tài khoản từ bảng `user_memories` vào system prompt riêng của phiên đó (lỗi DB khi nạp chỉ ghi log `memory_load_failed` và tiếp tục phiên với danh sách rỗng). Trong lúc trò chuyện, bot có hai tool chặn (`BLOCKING`, trả kết quả ngay; bot vẫn đáp lại tự nhiên):

- `save_memory(content)` — lưu một ghi nhớ ngắn (tối đa 200 ký tự; trùng sau chuẩn hoá chỉ cập nhật `updated_at`)
- `forget_memory(memory_id)` — xoá một ghi nhớ thuộc chính tài khoản của phiên

Backend chỉ ghi log sự kiện kèm `session_id` và `memory_id` (hoặc tên tool + loại lỗi khi lỗi DB), không bao giờ ghi nội dung ghi nhớ vào log.

## App Android

Cấu hình trong `android/local.properties` (không commit), tất cả đều tuỳ chọn:

```properties
api.base.url.debug=http://127.0.0.1:8000
api.base.url.release=https://voicebot.sonktx.io.vn
google.web.client.id=<Web client ID của Google OAuth>
```

Bản debug gọi `127.0.0.1:8000`, nên khi thử trên điện thoại thật cần `adb reverse tcp:8000 tcp:8000`.
Khi chạy local với `MAILER=console`, mã OTP nằm trong log backend:
`docker compose -f docker-compose.dev.yml logs backend --no-log-prefix | grep otp_console | tail -1`
