# VietCuE Voicebot: Tài khoản, lịch sử hội thoại và cá nhân hoá

- **Ngày:** 2026-12-01
- **Bối cảnh:** mở rộng đồ án `vn-culture-voicebot`; Plan 1 (backend) và Plan 2 (Android) đã có code, đang chờ thử trên điện thoại thật.
- **Trạng thái:** thiết kế đã được duyệt từng phần trong buổi brainstorm; chờ duyệt bản viết.
- **Liên hệ với spec gốc** (`2026-11-30-voicebot-design.md`): spec này **thay thế** các điểm sau của spec gốc: (1) `APP_TOKEN` tĩnh được bỏ, thay bằng JWT; (2) "lịch sử hội thoại" và "nhiều người dùng hoặc tài khoản" chuyển từ ngoài phạm vi sang trong phạm vi; (3) cấu hình phiên Gemini Live trở thành cấu hình theo từng người dùng. Mọi phần khác của spec gốc (RAG, Qdrant, giao thức audio, chống vọng) giữ nguyên.

## 1. Mục tiêu và phạm vi

Người dùng phải **đăng nhập** mới nói chuyện được với bot. Mỗi tài khoản có lịch sử hội thoại riêng và được bot "nhớ" thông tin cá nhân giữa các phiên.

**Trong phạm vi:**
- Đăng ký, đăng nhập bằng email + mật khẩu; xác nhận email bằng OTP 6 số; quên và đặt lại mật khẩu; đăng nhập bằng Google; đăng xuất.
- Postgres lưu người dùng, hội thoại, tin nhắn, ghi nhớ.
- Lưu transcript (chỉ chữ), màn hình Lịch sử trên app và **xoá từng cuộc trò chuyện** (chốt ngày 2026-12-01 để trả lời được câu hỏi quyền riêng tư ngay trên app).
- Cá nhân hoá: bot tự quyết định lưu và xoá ghi nhớ qua tool trong lúc nói; ghi nhớ được nạp vào prompt đầu mỗi phiên.
- Gửi email OTP qua Resend từ domain `sonktx.io.vn`.

**Ngoài phạm vi:**
- Chức năng xoá tài khoản.
- Màn hình xem hoặc sửa bộ nhớ của bot.
- Chế độ khách (không đăng nhập), hạn mức dùng theo người dùng, quyền quản trị.
- Lưu âm thanh.
- Xoá nhiều cuộc hội thoại cùng lúc hoặc "xoá tất cả" (chỉ xoá từng cuộc một).
- Đổi email hoặc sửa hồ sơ.

## 2. Các giai đoạn

Mỗi giai đoạn có plan riêng và cho ra phần mềm chạy được:

| Giai đoạn | Nội dung |
|---|---|
| G0 | Deploy sớm bản hiện tại (APP_TOKEN) lên EC2 để luôn có bản demo dự phòng |
| G1 | Tài khoản: Postgres, `/auth/*`, màn hình đăng nhập trên app, WebSocket dùng JWT. Thứ tự bên trong: email/OTP với `MAILER=console` → chuyển sang Resend → Google (cuối cùng, để không bị chặn bởi việc cấu hình bên ngoài) |
| G2 | Lịch sử hội thoại: lưu transcript, API, màn hình Lịch sử |
| G3 | Cá nhân hoá: tool `save_memory` / `forget_memory`, nạp ghi nhớ vào prompt |
| G4 | Deploy lại lên EC2, APK release, đánh giá cho báo cáo (như spec gốc, mục 7.3) |

## 3. Dữ liệu (Postgres 16)

Backend dùng SQLAlchemy 2.0 (async, asyncpg) và Alembic. Khoá chính UUID trừ khi ghi khác. Mọi bảng con tham chiếu `users` bằng `ON DELETE CASCADE`.

| Bảng | Cột chính | Ghi chú |
|---|---|---|
| `users` | `id`, `email` (chữ thường, bỏ khoảng trắng, **duy nhất**), `password_hash` (NULL nếu chỉ dùng Google), `display_name`, `email_verified_at`, `google_sub` (**duy nhất**, NULL được), `created_at` | Mật khẩu băm Argon2id |
| `email_otps` | `user_id`, `purpose` (`verify_email` \| `reset_password`), `code_hash`, `expires_at`, `attempts`, `consumed_at`, `created_at` | `code_hash` = HMAC-SHA256 với khoá suy ra từ `JWT_SECRET`, so sánh hằng thời gian. Sống 10 phút; tối đa 5 lần nhập sai; mã mới vô hiệu mã cũ cùng `purpose`; gửi lại cách nhau tối thiểu 60 giây |
| `refresh_tokens` | `user_id`, `token_hash` (SHA-256, duy nhất), `expires_at` (30 ngày), `revoked_at`, `replaced_by`, `created_at` | Token là 32 byte ngẫu nhiên, chỉ lưu bản băm |
| `conversations` | `user_id`, `started_at`, `ended_at`, `end_reason`, `title` | Chỉ mục `(user_id, started_at DESC)`; `title` lấy từ câu hỏi đầu tiên của người dùng, cắt tối đa 60 ký tự |
| `messages` | `id` (bigint tự tăng), `conversation_id`, `role` (`user` \| `bot`), `text`, `created_at` | Chỉ lưu các lượt đã hoàn tất, **không lưu âm thanh**; chỉ mục `(conversation_id, id)` |
| `user_memories` | `id` (bigint tự tăng), `user_id`, `content` (≤ 200 ký tự, có CHECK), `created_at`, `updated_at` | **Không giới hạn số mục.** Chỉ mục `(user_id, updated_at DESC)` |

Module mới trong `backend/app/`: `db.py`, `models.py`, `auth/` (`passwords`, `tokens`, `otp`, `google`, `mailer`, `ratelimit`, `routes`), `history.py`, `memory.py`. Phần RAG và Qdrant không đổi.

## 4. Xác thực

JSON qua HTTPS, tiền tố `/auth`.

### 4.1 Token

- **Access token:** JWT HS256 ký bằng `JWT_SECRET`, claims `sub` (user id), `name`, `iat`, `exp` (**15 phút**).
- **Refresh token:** chuỗi ngẫu nhiên, **30 ngày**, xoay vòng mỗi lần dùng: token cũ bị đánh dấu `revoked_at` và `replaced_by`. Nếu một token **đã thu hồi** bị trình lại thì thu hồi toàn bộ refresh token của người đó và trả `401 invalid_token`.
- Mật khẩu tối thiểu 8 ký tự.

### 4.2 Endpoint

| Endpoint | Hành vi |
|---|---|
| `POST /auth/register` `{email, password, display_name}` | Email đã có tài khoản **đã xác minh**: `409 email_taken`. Chưa có, hoặc có nhưng **chưa xác minh**: tạo hoặc cập nhật (mật khẩu, tên) tài khoản chưa xác minh, tạo OTP, gửi email, trả `201 {"status":"verification_required"}` |
| `POST /auth/verify-email` `{email, code}` | OTP đúng thì đặt `email_verified_at` và **đăng nhập luôn**, trả `{access_token, refresh_token, expires_in, user}` |
| `POST /auth/resend-otp` `{email, purpose}` | Gửi OTP mới; chưa đủ 60 giây thì `429 rate_limited` kèm `retry_after` (giây) |
| `POST /auth/login` `{email, password}` | Sai: `401 invalid_credentials` (thông báo chung). Đúng nhưng chưa xác minh: `403 email_not_verified` và tự gửi OTP mới. Đúng: trả token như trên |
| `POST /auth/refresh` `{refresh_token}` | Xoay vòng, trả cặp token mới |
| `POST /auth/logout` `{refresh_token}` | Thu hồi refresh token đó, `204` |
| `POST /auth/forgot-password` `{email}` | **Luôn trả `204`**; nếu email tồn tại và đã xác minh (kể cả tài khoản chỉ có Google) thì gửi OTP `reset_password` |
| `POST /auth/reset-password` `{email, code, new_password}` | OTP đúng thì đặt mật khẩu mới, thu hồi mọi refresh token, `204` |
| `POST /auth/google` `{id_token}` | Xem 4.3 |
| `GET /me` | Trả `{id, email, display_name}` (cần access token) |

### 4.3 Đăng nhập Google

Backend kiểm tra ID token bằng thư viện `google-auth` (`id_token.verify_oauth2_token`, chạy trong threadpool vì cần tải chứng chỉ): chữ ký, `iss`, `exp`, và `aud` = `GOOGLE_WEB_CLIENT_ID`; yêu cầu `email_verified = true`. Sau đó:
1. Tìm theo `google_sub`: có thì đăng nhập.
2. Không có thì tìm theo `email`: có thì **gộp** (gán `google_sub`, đặt `email_verified_at` nếu còn trống) rồi đăng nhập.
3. Không có thì tạo tài khoản mới (đã xác minh, không mật khẩu, `display_name` lấy từ claim `name` hoặc phần trước `@`).

### 4.4 Giới hạn tần suất (trong bộ nhớ, một tiến trình backend, mất khi restart)

- Đăng nhập sai: 5 lần trong 15 phút theo cặp (IP, email) thì `429 rate_limited`.
- Các endpoint gửi email (`register`, `resend-otp`, `forgot-password`): tối đa 10 lần mỗi giờ theo IP, để không đốt hạn mức Resend.

### 4.5 Đánh đổi đã chấp nhận

- `register` tiết lộ email nào đã có tài khoản (`409`); `forgot-password` thì không.
- Bộ đếm giới hạn tần suất nằm trong bộ nhớ.

### 4.6 Email

Tiếng Việt, bản HTML kèm bản văn bản; mã OTP nằm ngay trong tiêu đề (ví dụ "Mã xác nhận VietCuE Voicebot: 123456"). Gửi qua interface `Mailer` với hai cài đặt: `ConsoleMailer` (in OTP ra log, chỉ cho dev và test) và `ResendMailer` (gọi API Resend). `MAIL_FROM` dạng `VietCuE Voicebot <noreply@sonktx.io.vn>`.

## 5. Tích hợp vào phiên nói chuyện

### 5.1 Xác thực WebSocket

`/ws/voice` nhận `Authorization: Bearer <access token>` và kiểm tra JWT **không cần truy cập DB**. Token sai hoặc hết hạn: đóng với mã `4401`; app làm mới token rồi nối lại một lần. Token chỉ kiểm tra lúc kết nối, phiên đang chạy không bị cắt khi token hết hạn. Các mã đóng khác (`4429`, `1000`) và giao thức như spec gốc.

### 5.2 Luồng mỗi phiên

1. Xác thực, lấy `user_id` và `name` từ JWT.
2. Tạo dòng `conversations`.
3. Đọc ghi nhớ của người đó (tối đa **100 mục mới nhất theo `updated_at`** để giữ độ trễ khởi động và chi phí; không xoá mục nào).
4. Dựng system prompt = prompt gốc + tên người dùng + danh sách ghi nhớ + quy tắc ghi nhớ (5.3).
5. Mở phiên Gemini Live với cấu hình riêng này (`build_live_config` nhận thêm `system_instruction` và danh sách tool), chạy bridge như cũ.
6. Khi kết thúc, ghi `ended_at` và `end_reason`.

### 5.3 Ghi nhớ

Khai báo thêm hai tool: `save_memory(content)` và `forget_memory(memory_id)`. Bridge chuyển tool call qua một bộ định tuyến theo tên tool, có sẵn `user_id` của phiên.

- Danh sách trong prompt có dạng `[17] Tên là Lan, quê ở Huế`, để bot xoá hoặc sửa đúng mục khi thông tin đổi (xoá mục cũ rồi lưu mục mới).
- `forget_memory` chỉ xoá khi mục đó thuộc về người dùng của phiên.
- `save_memory` so khớp nguyên văn sau khi chuẩn hoá (cắt khoảng trắng, bỏ phân biệt hoa thường, gộp khoảng trắng): trùng thì chỉ cập nhật `updated_at`, không tạo mục mới.
- Prompt dặn bot:
  - chỉ lưu thông tin có ích lâu dài (tên, quê quán, nghề nghiệp, chủ đề quan tâm, trình độ);
  - **không lưu** thông tin nhạy cảm (sức khoẻ, tài chính, mật khẩu, số giấy tờ) và câu hỏi thông thường;
  - **nếu thông tin đã có trong danh sách thì không gọi `save_memory` nữa**.
- Hai tool này khai báo không chặn và trả kết quả im lặng (`NON_BLOCKING`, scheduling `SILENT`) để bot không ngừng nói hay thông báo "đã lưu". Hành vi này phải được xác nhận trên API thật khi triển khai; nếu không ổn thì chuyển sang `BLOCKING`. Tool `search_culture_kb` giữ nguyên `BLOCKING`.

### 5.4 Lịch sử

- `TranscriptRecorder` gom các đoạn transcript thành từng lượt, ghi vào `messages` khi đổi người nói, hết lượt (`TurnComplete`), bị ngắt lời hoặc hết phiên. Việc ghi đi qua một hàng đợi async riêng; lỗi DB chỉ được log, không làm hỏng cuộc nói chuyện.
- `GET /conversations?limit=20&before=<started_at ISO>`: danh sách `{id, title, started_at, ended_at}`, mới nhất trước.
- `GET /conversations/{id}`: `{id, title, started_at, messages: [{role, text, created_at}]}`. Người không phải chủ sở hữu nhận `404` (`not_found`).
- `DELETE /conversations/{id}`: xoá cuộc trò chuyện cùng toàn bộ tin nhắn (khoá ngoại `ON DELETE CASCADE`), trả `204`. Người không phải chủ sở hữu hoặc id không tồn tại nhận `404`. Danh sách `GET /conversations` chỉ trả những cuộc có ít nhất một tin nhắn (bấm Nói rồi Dừng ngay không để lại dòng trống trong lịch sử).
- Thêm mã lỗi `not_found` (404) vào bảng mã lỗi (mục 8).

## 6. Android

### 6.1 Màn hình (Navigation Compose, tiếng Việt)

| Màn hình | Nội dung |
|---|---|
| Đăng nhập | Email, mật khẩu, nút "Đăng nhập với Google", liên kết tới Đăng ký và Quên mật khẩu |
| Đăng ký | Tên hiển thị, email, mật khẩu (≥ 8 ký tự), sau đó sang Nhập OTP |
| Nhập OTP | 6 số, tự gửi khi đủ, nút "Gửi lại" có đếm ngược theo `retry_after` (mặc định 60 giây) |
| Quên mật khẩu | Nhập email, sau đó OTP và mật khẩu mới |
| Trang chính | Màn hình nói chuyện hiện có; menu trên thanh tiêu đề: Lịch sử, Đăng xuất (hiện tên và email) |
| Lịch sử | Danh sách cuộc trò chuyện (tải thêm khi cuộn tới cuối); mỗi dòng có nút thùng rác, bấm thì hiện hộp thoại xác nhận rồi xoá; bấm vào dòng để xem transcript (dùng lại bong bóng chat hiện có). Mở màn Lịch sử thì tự dừng phiên nói chuyện đang chạy |

### 6.2 Lớp dữ liệu và phiên đăng nhập

- `AuthApi` dùng OkHttp + kotlinx-serialization sẵn có (không thêm Retrofit); `AuthRepository` gói các lời gọi `/auth/*`, `/me`, `/conversations`.
- `SessionManager` giữ access token trong bộ nhớ, làm mới khi sắp hết hạn, có khoá (mutex) để nhiều lời gọi đồng thời chỉ làm mới một lần, và phát ra trạng thái đăng nhập; màn hình gốc chuyển giữa nhóm đăng nhập và nhóm chính theo trạng thái đó.
- `TokenStore` lưu refresh token đã mã hoá bằng Android Keystore (thư viện cụ thể chọn ở bước lập plan).
- Mở app: có refresh token thì thử làm mới. `401` thì về màn Đăng nhập; mất mạng thì hiện "Không có mạng" kèm nút thử lại, không đăng xuất.
- Gọi API gặp `401` thì làm mới và thử lại một lần, vẫn lỗi thì về màn Đăng nhập.
- `VoiceConnector` lấy token từ `SessionManager`; đóng với `4401` thì làm mới và nối lại một lần.

### 6.3 Đăng nhập Google

Credential Manager với "Sign in with Google" (`GetSignInWithGoogleOption`), lấy ID token và gửi tới `/auth/google`. Cần Google Play services trên máy; máy không có thì chỉ dùng được đăng nhập bằng email.

### 6.4 Cấu hình

`BuildConfig` thêm `API_BASE_URL` (debug `http://127.0.0.1:8000`, release `https://voicebot.sonktx.io.vn`) và `GOOGLE_WEB_CLIENT_ID`; URL WebSocket suy ra từ `API_BASE_URL` (đổi `http`→`ws`, `https`→`wss`, thêm `/ws/voice`). Bỏ `app.token`. Giá trị lấy từ `local.properties` (không commit). Phiên bản thư viện mới (navigation-compose, androidx.credentials, googleid) phải tương thích AGP 8.8 và compileSdk 35, chốt ở plan.

## 7. Cấu hình backend, Docker và deploy

**Biến môi trường backend** (`.env`, không commit): `DATABASE_URL`, `JWT_SECRET`, `GOOGLE_WEB_CLIENT_ID`, `RESEND_API_KEY`, `MAIL_FROM`, `MAILER` (`console` \| `resend`, mặc định `console` ở local), `APP_ENV` (`development` \| `production`). Bỏ `APP_TOKEN`. **Chốt an toàn:** `APP_ENV=production` kèm `MAILER=console` thì backend từ chối khởi động.

**Docker compose** (dev và prod): thêm service `postgres:16` (phiên bản chính xác chốt ở plan) có healthcheck `pg_isready`, volume `postgres_data`, không mở port ra ngoài, giới hạn RAM khoảng 256 MB. Backend chờ Postgres khoẻ rồi chạy `alembic upgrade head` trước khi mở uvicorn. Compose dev dùng thêm DB `voicebot_test` cho test. Không làm backup tự động; trước buổi demo có thể chạy `pg_dump` thủ công.

**RAM trên t3.small (2 GB):** Postgres ~150 MB, Qdrant ~70 MB, backend ~100 MB, cloudflared ~30 MB, cộng swap 2 GB. Vừa đủ.

**Công cụ cho dev:** `mic_client.py` nhận `--email` và `--password`, tự đăng nhập để lấy token.

**Việc người dùng phải tự làm:**
1. **Resend:** tạo tài khoản, thêm domain `sonktx.io.vn`, chép các bản ghi DNS (SPF/DKIM) vào Cloudflare ở chế độ "DNS only", tạo API key.
2. **Google Cloud Console:** tạo project và màn hình đồng ý OAuth; tạo OAuth client loại **Web** (lấy Client ID cho `GOOGLE_WEB_CLIENT_ID`) và loại **Android** (package `com.example.vnculturevoicebot` + SHA-1 của keystore ký app; APK release hiện ký bằng debug key nên cùng một SHA-1). Ở chế độ Testing chỉ các tài khoản trong danh sách test user đăng nhập được, nên phải thêm tài khoản dùng khi demo, hoặc publish app (chỉ dùng scope cơ bản nên thường không cần xét duyệt).
3. **Cloudflare Tunnel:** thêm public hostname `voicebot.sonktx.io.vn` → `http://backend:8000`.

## 8. Xử lý lỗi

- **Khuôn lỗi API:** `{"error": {"code": "...", "message": "..."}}`. Mã: `invalid_request` (400), `weak_password` (400), `otp_invalid` (400), `otp_expired` (400), `invalid_credentials` (401), `invalid_token` (401), `google_token_invalid` (401), `email_not_verified` (403), `email_taken` (409), `rate_limited` (429, kèm `retry_after`), `otp_too_many_attempts` (429), `mail_send_failed` (502), `service_unavailable` (503), `not_found` (404). App ánh xạ `code` sang câu tiếng Việt, mã lạ thì hiện thông báo chung.
- **Gửi mail lỗi:** tài khoản và OTP vẫn được lưu, trả `502 mail_send_failed`, người dùng bấm "Gửi lại".
- **Postgres lỗi:** `/auth/*` và `/conversations` trả `503`. Phiên nói chuyện **vẫn chạy**: không đọc được ghi nhớ thì dùng prompt gốc; ghi lịch sử lỗi thì chỉ log và bỏ qua; tool ghi nhớ lỗi thì trả `saved: false` để bot nói tiếp.
- **Log:** không bao giờ ghi mật khẩu, refresh token hay access token; OTP chỉ xuất hiện trong log khi dùng `ConsoleMailer` ở môi trường development.

## 9. Kiểm thử

### 9.1 Backend (pytest, Postgres thật)

Dùng DB `voicebot_test` trong compose dev, schema tạo bằng Alembic, dọn bảng giữa các test (test sẽ **fail rõ ràng** nếu Postgres không chạy, không bị bỏ qua). Mailer giả bắt lấy OTP. Phạm vi:
- Băm mật khẩu; JWT (hết hạn, bị sửa); xoay vòng refresh token và phát hiện dùng lại.
- OTP: hết hạn, quá 5 lần sai, thời gian chờ gửi lại, mã mới vô hiệu mã cũ.
- Toàn bộ `/auth/*` qua httpx, gồm cả gộp tài khoản Google với email đã có (hàm xác minh Google được thay bằng bản giả).
- Giới hạn tần suất với đồng hồ giả.
- Ghi nhớ: lưu, bỏ qua bản trùng, xoá đúng chủ, nạp tối đa 100 mục mới nhất.
- Lịch sử: gom lượt đúng; người này không xem được dữ liệu người kia.
- WebSocket với JWT hợp lệ, hết hạn, sai chữ ký; phiên vẫn chạy khi DB lỗi.
- Chốt an toàn `APP_ENV=production` + `MAILER=console`.

### 9.2 Android

Unit test các ViewModel (đăng nhập, đăng ký, OTP) bằng fake, `AuthRepository` bằng MockWebServer, logic "làm mới một lần" của `SessionManager`. Google và Keystore thử thủ công.

### 9.3 Thủ công trên điện thoại (checklist demo)

1. Đăng ký, nhận email OTP thật, nhập mã, vào thẳng app.
2. Nói "Mình tên Lan, quê ở Huế", kết thúc phiên.
3. Mở phiên mới: bot chào đúng tên.
4. Phiên cũ hiện trong Lịch sử.
5. Đăng xuất, đăng nhập bằng Google với cùng email: vẫn thấy lịch sử và ghi nhớ cũ.
6. Đọc khoảng 10 câu mẫu (có thông tin có ích, thông tin nhạy cảm, câu hỏi thường) và ghi lại bot lưu đúng hay sai, làm số liệu cho báo cáo.

## 10. Rủi ro chính

| Rủi ro | Giảm thiểu |
|---|---|
| Hành vi `NON_BLOCKING` + `SILENT` cho tool ghi nhớ chưa kiểm chứng trên Live API | Thử trên API thật ngay khi làm G3; có phương án `BLOCKING` |
| Bot lưu nhầm hoặc lưu thông tin nhạy cảm | Quy tắc trong prompt; đánh giá thủ công mục 9.3.6; mỗi ghi nhớ ngắn và xoá được bằng `forget_memory` |
| Xác minh domain Resend chậm hoặc email vào spam | Làm sớm (người dùng); `mail_send_failed` + "Gửi lại"; thử trên nhiều hộp thư trước buổi demo |
| Google OAuth ở chế độ Testing chặn tài khoản lạ | Thêm test user hoặc publish app; email + mật khẩu luôn dùng được |
| Máy không có Google Play services | Đăng nhập bằng email vẫn hoạt động |
| RAM t3.small | Giới hạn bộ nhớ từng container, swap 2 GB, theo dõi `docker stats` sau khi deploy |
| Lạm dụng gửi email làm cạn hạn mức Resend | Giới hạn 10 lần mỗi giờ theo IP cho các endpoint gửi email |
