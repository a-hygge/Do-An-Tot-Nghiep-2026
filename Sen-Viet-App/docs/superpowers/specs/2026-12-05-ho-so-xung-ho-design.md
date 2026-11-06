# Hồ sơ xưng hô: năm sinh, giới tính và cách bot xưng hô

Ngày: 2026-12-05. Trạng thái: đã được người dùng đồng ý thiết kế (hội thoại ngày 2026-12-05).

## 1. Mục tiêu

Hiện bot gọi mọi người dùng là "anh" (mô hình tự chọn), sai với nữ hoặc người lớn tuổi. Commit `1f359dc` đã đổi tạm sang "mình – bạn" cho tất cả. Spec này thay bằng xưng hô theo năm sinh và giới tính của người dùng, như người Việt xưng hô ngoài đời.

Phạm vi: thu thập năm sinh và giới tính (đăng ký, màn hồ sơ một lần, màn Tài khoản), lưu ở backend, tính cặp xưng hô và đưa vào prompt của phiên.

Ngoài phạm vi: đổi giọng hay hình nhân vật theo tuổi, các cá nhân hoá khác theo tuổi, tách tài khoản trẻ em.

## 2. Quyết định đã chốt

| Câu hỏi | Quyết định |
|---|---|
| Thu thập ở đâu | Form đăng ký bắt buộc; ai chưa có (đăng nhập Google, tài khoản cũ) thấy màn "Hoàn thiện hồ sơ" bắt buộc một lần sau đăng nhập; sửa lại được trong màn Tài khoản |
| Nhập tuổi | Năm sinh, chọn bằng bánh xe cuộn kiểu iOS, không gõ tay |
| Vai của bot | Hướng dẫn viên nữ trẻ khoảng 25 tuổi; "Cô Hương" chỉ là tên nhân vật |
| Giới tính | Ba lựa chọn: Nam, Nữ, Không muốn nói |

## 3. Bảng xưng hô

Tuổi = năm hiện tại (UTC của server) − năm sinh. Chọn "Không muốn nói" thì dùng "mình – bạn" ở mọi tuổi.

| Tuổi | Nam | Nữ | Bot tự xưng |
|---|---|---|---|
| dưới 18 | em | em | chị |
| 18–30 | bạn | bạn | mình |
| 31–44 | anh | chị | em |
| 45–64 | chú | cô | cháu |
| 65 trở lên | ông | bà | cháu |

Các mốc: 17 → dưới 18, 18 → trẻ; 30 → trẻ, 31 → trung niên; 44 → 31–44, 45 → 45–64; 64 → 45–64, 65 → cao tuổi.

Khi gọi kèm tên, dùng tên gọi (từ cuối của tên hiển thị, theo cách đặt tên của người Việt): "chú Nam", "bạn Lan", "em Hoa". Hồ sơ chưa có (năm sinh hoặc giới tính rỗng) thì dùng "mình – bạn". Người dùng yêu cầu cách xưng hô khác trong cuộc trò chuyện thì bot làm theo.

## 4. Backend

### 4.1 Dữ liệu
- Migration `0004_profile`: bảng `users` thêm `birth_year SMALLINT NULL` và `gender VARCHAR(12) NULL` với ràng buộc `gender IN ('male','female','undisclosed')`. Tài khoản cũ để rỗng.
- Model `User` thêm hai trường tương ứng.

### 4.2 API
- `POST /auth/register`: thêm `birth_year` (int) và `gender` (chuỗi) bắt buộc; sai khoảng hay sai giá trị trả `invalid_request` (400) như các lỗi hiện có. Khoảng hợp lệ: 1930 ≤ năm sinh ≤ năm hiện tại − 5. Đăng ký lại tài khoản chưa xác minh email thì cập nhật cả hai trường như đang cập nhật tên.
- `_user_payload` (dùng cho `/auth/login`, `/auth/verify-email`, `/auth/refresh`, `/auth/google`, `/me`) thêm `birth_year`, `gender` (có thể null) và `profile_complete` (true khi cả hai khác null).
- `PATCH /me/profile` (cần Bearer token): body `{birth_year, gender}`, cùng kiểm tra như đăng ký, trả payload người dùng mới. Token sai trả `invalid_token`.
- Năm sinh và giới tính không đưa vào access token (JWT) và không ghi vào log.

### 4.3 Xưng hô
- Module mới `app/addressing.py`:
  - `Address(bot: str, user: str)` (dataclass bất biến).
  - `address_for(birth_year: int | None, gender: str | None, now_year: int) -> Address`: hàm thuần theo bảng ở mục 3, hồ sơ thiếu thì trả `Address("mình", "bạn")`.
  - `given_name(display_name: str) -> str`: từ cuối của tên đã chuẩn hoá khoảng trắng.
- `build_system_prompt(name, memories, address)`:
  - Gỡ quy tắc 7 cố định trong `SYSTEM_PROMPT` (đã thêm ở `1f359dc`); thay bằng đoạn "Xưng hô" thêm vào cuối, luôn có mặt: "Bạn tự xưng là {bot} và gọi người dùng là {user}. Khi gọi tên, nói '{user} {tên gọi}'. Không dùng đại từ khác, trừ khi người dùng yêu cầu cách xưng hô khác."
  - Hồ sơ thiếu thì đoạn này nêu cặp "mình – bạn", và vẫn cấm "anh", "chị", "em", "ông", "bà", "cô", "chú".
  - Đoạn tên người dùng hiện có (dòng "Người dùng đang trò chuyện với bạn tên là …") bỏ câu cấm đại từ, vì đoạn Xưng hô đã thay.
- `app/main.py`, ở nơi dựng prompt cho phiên: lấy hồ sơ qua `request.app.state.auth.get_user(claims.user_id)` (lỗi hay không tìm thấy thì dùng hồ sơ rỗng), tính `address_for(..., now_year)`, truyền vào `build_system_prompt`. Ghi log `session_start` thêm trường `address` dạng "bot/user" (ví dụ "em/anh"), không ghi tuổi hay giới tính.

## 5. Android

### 5.1 Mô hình dữ liệu và mạng
- `UserDto`: thêm `birthYear: Int?`, `gender: String?`, `profileComplete: Boolean` với giá trị mặc định (null/false) để tương thích phản hồi cũ.
- `AuthApi.register` thêm `birthYear`, `gender`. Thêm `AuthApi.updateProfile(birthYear, gender): UserDto` gọi `PATCH /me/profile` kèm access token (theo cách các API cần đăng nhập hiện có, ví dụ lịch sử).
- `AuthRepository.register(...)` thêm hai tham số; thêm `updateProfile(birthYear, gender)` gọi API rồi báo `SessionManager`.
- `SessionManager.updateUser(user: UserDto)`: nếu đang `LoggedIn` thì thay `user` trong state.
- Kiểu `Gender { MALE, FEMALE, UNDISCLOSED }` với giá trị gửi lên (`male`, `female`, `undisclosed`) và nhãn hiển thị (Nam, Nữ, Không muốn nói).

### 5.2 Thành phần giao diện dùng chung
- `BirthYearWheel`: bánh xe cuộn dọc kiểu iOS. Dựa trên `LazyColumn` với `rememberSnapFlingBehavior`, dòng giữa phóng to, đậm; hai dòng cạnh mờ dần; thanh làm nổi bật dòng giữa; rung nhẹ khi đổi năm. Phạm vi từ 1930 tới năm hiện tại − 5, mặc định đứng ở 2000. Trạng thái (năm đang chọn) phát ra qua callback `onYearChange`.
- `GenderSelector`: ba lựa chọn dạng `SingleChoiceSegmentedButtonRow` (hoặc ba nút chọn một) trên cùng một hàng.
- Hàm thuần `BirthYearRange` (năm nhỏ nhất, năm lớn nhất, năm mặc định theo năm hiện tại) và `yearAtIndex`/`indexOfYear` để kiểm thử được mà không cần giao diện.

### 5.3 Màn hình
- `RegisterScreen`/`RegisterViewModel`: thêm năm sinh (luôn có giá trị, mặc định 2000, người dùng cuộn để đổi) và giới tính (chưa chọn lúc đầu, bắt buộc chọn); thiếu giới tính thì hiện lỗi "Vui lòng chọn giới tính".
- `CompleteProfileScreen`/`CompleteProfileViewModel` (mới): chào, giải thích ngắn ("Để Cô Hương xưng hô cho đúng"), hai thành phần ở trên, nút "Tiếp tục". Lưu thành công thì state `LoggedIn` có `profileComplete = true` và `AppRoot` chuyển tiếp.
- `AppRoot`: thêm `RootScreen.CompleteProfile` khi `LoggedIn` và `!user.profileComplete`, hiển thị trước `Home`.
- `AccountScreen`: thêm một dòng "Cách xưng hô" hiện giá trị hiện tại (ví dụ "2001 · Nữ") và chạm vào để sửa trong hộp thoại dùng lại hai thành phần chung, lưu qua `updateProfile`.

## 6. Kiểm thử

- Backend (pytest):
  - `address_for` đủ các mốc 17/18, 30/31, 44/45, 64/65 cho cả nam, nữ, không muốn nói; hồ sơ thiếu; `given_name` (tên nhiều từ, tên một từ, nhiều khoảng trắng).
  - Đăng ký: thiếu hay sai năm sinh/giới tính trả 400; hợp lệ thì lưu; đăng ký lại tài khoản chưa xác minh cập nhật hồ sơ.
  - `/me` và các phản hồi đăng nhập có `profile_complete`; `PATCH /me/profile` hợp lệ, sai khoảng, sai token.
  - `build_system_prompt` chứa đúng cặp xưng hô, tên gọi và dạng mặc định; migration chạy được và có thể hoàn tác (`alembic downgrade`).
- Android (JUnit): `BirthYearRange`, ViewModel đăng ký (thiếu giới tính, đủ thì gọi repository), ViewModel hoàn thiện hồ sơ, `SessionManager.updateUser`, phân tích `UserDto` có và không có trường mới.
- Thực tế sau deploy: tạo tài khoản tạm trên production, đặt hồ sơ ở vài độ tuổi và giới tính (qua `PATCH /me/profile`), gửi tin nhắn chữ qua WebSocket, kiểm tra bot dùng đúng cặp xưng hô; sau đó xoá tài khoản tạm. Trên điện thoại: đăng ký, đăng nhập Google tài khoản mới (màn hồ sơ), sửa trong Tài khoản.

## 7. Rủi ro và giới hạn

- Mô hình Live có thể không giữ nhất quán xưng hô trong cả phiên dài; đã giảm bằng cách đặt quy tắc trong prompt và đo thực tế ở mục 6.
- Tuổi tính theo năm nên sai lệch tối đa một tuổi so với tuổi thật ở các mốc.
- Tài khoản cũ và người dùng Google không có hồ sơ cho tới khi hoàn thiện; trong thời gian đó vẫn dùng "mình – bạn".
- Thông tin tuổi và giới tính là dữ liệu cá nhân: chỉ dùng cho xưng hô, không đưa vào log, JWT hay ghi nhớ của bot.
