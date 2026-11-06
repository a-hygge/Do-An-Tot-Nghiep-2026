# Thiết kế lại giao diện: giao diện sáng, nhân vật cô hướng dẫn viên, màn hình đẹp

Ngày 2026-12-02. Mở rộng spec `2026-12-01-accounts-memory-design.md` (mục 6 Android). Các hình phác thảo đã được người dùng duyệt nằm ở `.superpowers/brainstorm/` (không commit).

## 1. Mục tiêu

1. Chỉ dùng **giao diện sáng**, bỏ giao diện tối và màu động theo hệ thống.
2. App có **logo/icon** riêng và **mọi màn hình** được làm đẹp, nhất quán (không còn nút và ô nhập mặc định của Material).
3. Thêm **nhân vật cô hướng dẫn viên** (phụ nữ mặc áo dài, đội nón lá, phong cách chibi) có nhiều trạng thái và chuyển động, là tâm điểm của màn Nói chuyện.
4. Giữ nguyên toàn bộ chức năng đang có (đăng nhập, lịch sử, xoá cuộc trò chuyện, ghi nhớ).

## 2. Các quyết định đã chốt

| Mục | Quyết định |
|---|---|
| Phong cách | **B1 "Lụa & Sen" mức nhạt vừa**: xanh ngọc, kem, hồng sen, nền trắng xanh |
| Chủ đề | Chỉ sáng. `darkTheme` và `dynamicColor` bị bỏ |
| Icon | **Lucide** (`com.composables:icons-lucide-android`). Cấm emoji làm icon |
| Logo/icon app | **Gương mặt cô** (thay icon Android mặc định), có bản tròn, vuông bo và đơn sắc |
| Nhân vật | **Chibi**, 6 dáng: Lắng nghe, Suy nghĩ, Đang nói, Chào, Vui mừng, Ngại ngùng |
| Chuyển động | **Mức B**: thở nhẹ, đung đưa nón và ruy băng, nhún khi đổi dáng, mờ chéo giữa dáng, chớp mắt ngẫu nhiên, miệng theo âm lượng giọng bot. Lùi về mức A (bỏ chớp mắt và miệng) nếu căn chỉnh không đẹp |
| Màn Nói chuyện | Nhân vật phủ gần hết màn, đứng giữa ao sen, cỡ ~75% chiều rộng, nón luôn trọn khung. Nút và chữ nổi lên bằng nền kính mờ |
| Điều hướng | **Thanh 3 tab dưới**: Trò chuyện, Lịch sử, Tài khoản |
| Gợi ý câu hỏi | Hàng chip dưới nhân vật, chạm là hỏi ngay (cần thêm tin nhắn văn bản trong giao thức, xem mục 6) |
| Tên nhân vật | **Cô Hương** (một hằng chuỗi duy nhất `character_name`, dễ đổi) |

## 3. Hệ thống thiết kế

**Màu** (`ui/theme/Color.kt`):
- `Background #F8FBF8`, `Surface #FFFFFF`, `SurfaceTint #E3F3EA` (nền chip, tab đang chọn, ô vòng sáng quanh nhân vật).
- `Primary #3F8F7A` dùng cho icon, viền focus, điểm nhấn; **`PrimaryStrong #2F7D68` dùng làm nền nút chính** vì chữ trắng trên `#3F8F7A` chỉ đạt tương phản 3,9:1, trong khi `#2F7D68` đạt ≥ 4,5:1 (có unit test kiểm).
- `Lotus #EF8FA5` (nút dừng, nhấn phụ), `Danger #C0566F` (đăng xuất, xoá), `OnSurface #24443B` (chữ), `Outline #D6E8DF` (viền), `Muted #7E9E93` (chữ phụ, icon phụ).

**Chữ** (`ui/theme/Type.kt`, phông nhúng trong `res/font/`): **Be Vietnam Pro** (Regular 400, Medium 500, SemiBold 600, Bold 700) cho nội dung; **Lora** (bản biến thiên `Lora[wght]`) cho tiêu đề. Lora dùng `FontVariation` từ API 26; trên API 24–25 hạ về dáng thường (chấp nhận). Cả hai giấy phép OFL, thêm tệp giấy phép vào repo.

**Hình khối:** góc bo 12 dp cho ô nhập, 18–20 dp cho nút, 14–16 dp cho thẻ, tấm nền auth bo 26 dp ở hai góc trên; bóng nhẹ chỉ dùng ở nút chính và thẻ nổi.

**Thành phần dùng chung** (`ui/components/`): `AppButton` (chính, viền, tải), `AppTextField` (icon đầu, hiện/ẩn mật khẩu, thông báo lỗi), `OtpInput` (6 ô, tự nhảy ô, dán mã), `AppCard`, `GlassSurface` (nền kính mờ trắng 72–74%), `SectionLabel`, `MascotImage`. Icon qua một tệp `AppIcons.kt` bọc Lucide để màn hình không phụ thuộc trực tiếp vào thư viện.

## 4. Màn hình

Mọi màn có cùng nền, tiêu đề Lora, nút và ô nhập thống nhất.

- **Splash:** logo (mặt cô) và dòng "Hướng dẫn viên văn hoá Việt".
- **Đăng nhập / Đăng ký / Quên mật khẩu:** đầu màn là cô (Chào ở Đăng nhập) trên nền sen sáng, bên dưới là tấm trắng bo góc chứa form. Có nút hiện/ẩn mật khẩu, đường kẻ "hoặc", nút Google viền, liên kết chuyển màn.
- **Xác minh OTP:** cô Suy nghĩ cỡ nhỏ, sáu ô số, đếm ngược gửi lại.
- **Trò chuyện:** giai đoạn 1 (plan 8) giữ chức năng cũ nhưng dùng phông, màu, nút mới; giai đoạn 2 (plan 9) thay bằng màn nhân vật phủ màn.
- **Lịch sử:** thẻ bo tròn, nhóm theo ngày ("Hôm nay", "Hôm qua", `dd/MM/yyyy`), mỗi thẻ có tiêu đề, trích đoạn, giờ, icon thùng rác (có hộp thoại xác nhận như cũ); trống thì hiện cô Ngại ngùng và lời nhắn.
- **Chi tiết cuộc trò chuyện:** bong bóng lời bạn và bot theo màu mới, thanh trên có nút quay lại.
- **Tài khoản (mới):** mặt cô làm ảnh đại diện, tên, email, mục "Giới thiệu ứng dụng" (hộp thoại: tên, phiên bản, mô tả ngắn), nút Đăng xuất; thanh dưới vẫn hiện.
- **Điều hướng:** `MainScaffold` có thanh 3 tab. Màn chi tiết cuộc trò chuyện ẩn thanh dưới. Rời tab Trò chuyện khi đang có phiên thì tự dừng phiên (như cũ khi mở Lịch sử). Menu ⋮ bị bỏ, "Đăng xuất" chuyển sang tab Tài khoản.

## 5. Nhân vật (làm ở plan 9)

- **Tài nguyên:** sáu dáng sinh bằng AI từ nhân vật chibi đã chọn (`gemini-3.1-flash-image`, ảnh tham chiếu), **tách nền** thành ảnh trong suốt (WebP), cùng **một nền ao sen cố định** sinh riêng không có người. Dáng đổi mà nền không chớp. Nền và dáng lưu trong `res/drawable-nodpi/`.
- **Thành phần:** `AvatarStage` vẽ nền sen phủ màn, nhân vật cỡ ~75% chiều rộng neo phía dưới; `MascotState` (enum 6 dáng) được `VoiceViewModel` suy ra từ trạng thái hiện có (chờ/nghe/tra cứu/đang nói/lỗi) cộng tín hiệu "Chào" lúc bắt đầu phiên.
- **Trạng thái Vui mừng:** kích khi lời người dùng chứa từ cảm ơn/khen (so khớp từ khoá tiếng Việt đơn giản), giữ ~2 giây rồi về Lắng nghe.
- **Chuyển động:** thở (scale/translate vô hạn), ruy băng và nón đung đưa (xoay nhẹ), nhún khi đổi dáng, mờ chéo ~200 ms. Chớp mắt ngẫu nhiên 3–5 s; miệng là hình vẽ phủ lên khuôn mặt, độ mở theo RMS của đoạn PCM đang phát (`AndroidVoiceAudio` phát ra mức âm lượng). Vị trí mắt/miệng cho từng dáng nằm trong một bảng căn chỉnh nhỏ, có chế độ debug hiện khung để tinh chỉnh.
- **Màn Nói chuyện:** pill trạng thái kính mờ ở trên ("Đang lắng nghe", "Đang nói" + sóng âm), hàng chip gợi ý ở dưới, nút micro lớn (xanh ngọc) đổi thành nút dừng (hồng sen) khi có phiên, khung kính mờ hiện lời bot gần nhất phía trên nút, thanh 3 tab dưới cùng.

## 6. Thay đổi backend (plan 9)

Thêm tin nhắn văn bản vào giao thức WebSocket để chip gợi ý hoạt động: app gửi `{"type": "text", "text": "..."}` (≤ 500 ký tự, chuẩn hoá khoảng trắng, rỗng bị bỏ). Backend gọi `send_realtime_input(text=...)` (đã thử hoạt động với model hiện tại), phát `InputTranscript(text, finished=True)` cho recorder và app để lời hỏi vẫn vào Lịch sử và hiện trên màn hình. Các thay đổi khác của backend: không có.

## 7. Kiểm thử

- **Unit test mới (JVM):** tương phản màu nút chính ≥ 4,5:1; nhóm ngày của Lịch sử ("Hôm nay/Hôm qua/dd/MM/yyyy", có múi giờ); logic `OtpInput` (lọc chữ số, xoá lùi, dán 6 số); ánh xạ trạng thái → `MascotState` và nhận lời cảm ơn (plan 9); RMS âm lượng (plan 9). 104 test hiện có phải còn xanh.
- **Thủ công trên điện thoại:** từng màn, xoay màn hình, bàn phím che ô nhập, cỡ chữ lớn của hệ thống, nền tối của hệ thống không làm đổi màu app, hiệu năng hoạt hình (không giật trên Poco F3).
- Giao diện không có test tự động nên mỗi plan kết thúc bằng một task thử tay có danh sách kiểm.

## 8. Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Thư viện Lucide không build được với Kotlin 2.0.0 / AGP 8.8 | Thử các phiên bản; nếu không được thì tự khai báo khoảng 16 icon cần dùng thành `ImageVector` từ dữ liệu SVG của Lucide |
| Lora biến thiên không hỗ trợ API < 26 | Chấp nhận dáng thường ở máy cũ |
| Tách nền để viền răng cưa, lem màu mint | Dùng mô hình tách nền (rembg), kiểm tra bằng mắt trên nền ao sen; làm mịn viền alpha |
| Căn chỉnh mắt/miệng từng dáng không đẹp | Lùi về mức A, không chặn các phần khác |
| Mất ổn định hình dáng cô giữa các lần sinh ảnh | Mọi dáng sinh từ cùng một ảnh tham chiếu; đã thử cho 6 dáng giữ nhất quán tốt |
| Dung lượng APK tăng | Ảnh WebP nén, khoảng 150–250 KB mỗi dáng; tổng tăng < 3 MB |

## 9. Ngoài phạm vi

Màn quản lý ghi nhớ; chọn giọng nói; video AI (khoá hiện không có model video); đa ngôn ngữ; giao diện tối; máy tính bảng.

## 10. Chia plan

1. **Plan 8, Nền tảng giao diện:** tài nguyên ảnh nhân vật ban đầu (Claude tạo), giao diện sáng + phông + màu, Lucide, thành phần chung, icon app, làm lại các màn auth/Splash/Lịch sử/Chi tiết/Tài khoản, thanh 3 tab, màn Trò chuyện khoác giao diện mới.
2. **Plan 9, Nhân vật và màn Nói chuyện:** nền ao sen và ảnh các dáng hoàn chỉnh, `AvatarStage`, trạng thái và chuyển động, chớp mắt/miệng, màn Nói chuyện mới, gợi ý câu hỏi kèm tin nhắn văn bản ở backend.
