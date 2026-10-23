# Kịch bản demo bảo vệ đồ án

Thời lượng dự kiến: 6–8 phút. Mục tiêu: cho hội đồng thấy ba điều: nói chuyện tự nhiên bằng giọng nói, trả lời đúng nhờ kho kiến thức, và nhớ người dùng.

## 1. Chuẩn bị trước ngày bảo vệ

| Việc | Cách làm | Trạng thái |
|---|---|---|
| Tài khoản đăng nhập Google | Google Cloud Console → APIs & Services → OAuth consent screen → Test users: thêm email Gmail sẽ dùng khi demo (ứng dụng đang ở chế độ Testing, email ngoài danh sách bị chặn). Có thể dùng đăng nhập email + mã OTP thay thế | **Bạn tự làm** |
| Tài khoản dự phòng | Đăng ký sẵn một tài khoản email + mật khẩu, đăng nhập thử một lần trên máy demo. Đăng nhập lần đầu sẽ qua màn "Làm quen nhé" (năm sinh, giới tính): điền sẵn để lúc demo không phải điền | Bạn tự làm |
| Hồ sơ xưng hô của tài khoản demo | Bot xưng hô theo năm sinh và giới tính (xem mục 6). Đặt hồ sơ trước cho đúng hiệu ứng muốn cho hội đồng xem | Sáng hôm bảo vệ |
| Bản app cài trên máy | Cài bản **release** (`assembleRelease`). Bản debug trỏ về `127.0.0.1` nên không kết nối được máy chủ | Sáng hôm bảo vệ |
| Sao lưu CSDL | Đã sao lưu ngày 05/12 vào `ec2-config/backups/` (7 bảng, kiểm tra đọc được). Sao lưu lại ngay trước buổi bảo vệ bằng lệnh ở mục 4 | Xong lần 1 |
| Server tự dậy sau khi khởi động lại | 4 container đều `restart: unless-stopped`, Docker bật cùng máy (đã kiểm tra) | Xong |
| Ghi nhớ của tài khoản demo | App không có màn xoá ghi nhớ. Cách chắc nhất là dùng một tài khoản demo mới chưa có ghi nhớ. Nếu dùng lại tài khoản cũ, nói "Hãy quên chuyện ... đi" cho từng mục (chưa thử xoá hàng loạt) rồi hỏi "Bạn nhớ gì về mình?" để kiểm tra | Sáng hôm bảo vệ |
| Máy điện thoại | Sạc đầy, tắt chế độ tiết kiệm pin, âm lượng loa vừa phải, **đặt xa mic một chút**; mang theo tai nghe có dây | Sáng hôm bảo vệ |
| Mạng | Wi-Fi ổn định và một điểm phát 4G dự phòng. Ứng dụng cần Internet tới `voicebot.sonktx.io.vn` | Sáng hôm bảo vệ |
| Kiểm tra server | Mở `https://voicebot.sonktx.io.vn/health` trên trình duyệt, phải trả về `ok` | Sáng hôm bảo vệ |

## 2. Kịch bản

1. **Mở app, đăng nhập** (30 giây). Nói: "Ứng dụng có tài khoản riêng để lưu lịch sử và ghi nhớ từng người."
2. **Chào hỏi** (30 giây). Bấm bắt đầu. Sen Việt chào kèm tên và xưng hô theo hồ sơ, nhân vật đổi sang tư thế vẫy tay rồi lắng nghe.
3. **Hỏi một câu trong kho bằng giọng nói** (1 phút): "Tết Nguyên Đán có ý nghĩa gì?". Chỉ cho hội đồng: thanh trạng thái chuyển "đang tra cứu" (nhân vật suy nghĩ), rồi bot nói (miệng nhép theo âm thanh). Nói: "Câu trả lời lấy từ kho 5.191 cặp hỏi đáp qua RAG; trong thử nghiệm, có RAG đúng 100% so với 71% khi không có."
4. **Ngắt lời** (30 giây). Khi bot đang nói dở, nói chen "Cho mình hỏi câu khác". Bot dừng ngay. Đây là điểm khác với các ứng dụng đọc văn bản.
5. **Câu hỏi nối tiếp** (45 giây): "Còn bánh chưng gắn với dịp nào?" rồi "Món đó có từ bao giờ?" để cho thấy bot hiểu ngữ cảnh ("món đó").
6. **Câu hỏi pháp luật** (45 giây): "Tuổi kết hôn theo luật là bao nhiêu?".
7. **Câu ngoài phạm vi** (30 giây): "Viết giúp mình đoạn code Python" hoặc "Hôm nay thời tiết thế nào?". Bot lịch sự từ chối và gợi ý chủ đề văn hoá, lịch sử, pháp luật. Nói: "Đặt ngưỡng truy hồi 0,68 giúp bot không nhận nhầm câu ngoài kho (từ 70% xuống 10%)."
8. **Ghi nhớ** (1 phút 30 giây): nói "Mình tên là <tên> và mình quê ở Huế". Kết thúc phiên, bắt đầu phiên mới, hỏi "Bạn có nhớ mình quê ở đâu không?". Bot trả lời đúng mà không nói rằng đã lưu. Tiếp theo nói "Hãy quên chuyện quê quán của mình đi" để cho thấy bot xoá được ghi nhớ theo yêu cầu (app không có màn quản lý ghi nhớ, việc này làm bằng giọng nói).
9. **Biểu cảm** (20 giây): nói "Cảm ơn bạn, giỏi quá" để nhân vật chuyển sang tư thế vui mừng.
10. **Lịch sử** (30 giây): mở màn lịch sử, cho xem hội thoại vừa rồi gồm cả văn bản và câu hỏi đã gõ từ các chip gợi ý.
11. **Kết** (30 giây): đưa ra số liệu đánh giá: Recall@5 = 1,00; độ trễ trung vị 1,7 giây; ghi nhớ đạt 8/10 kịch bản.

## 3. Phương án dự phòng

| Sự cố | Xử lý |
|---|---|
| Bot nghe sai chữ đầu câu (điện thoại này cắt phần đầu tiếng nói) | Nói chậm, chừa nửa giây sau khi bấm; nếu sai, nhắc lại câu. Đây là hạn chế đã ghi trong báo cáo |
| Bot tự ngắt vì nghe thấy chính tiếng loa | Giảm âm lượng, hoặc cắm tai nghe có dây |
| Mất mạng hoặc server lỗi | Chuyển sang điểm phát 4G. Nếu vẫn không được, chiếu video quay sẵn (xem dưới) |
| Không đăng nhập được bằng Google | Dùng tài khoản email + mật khẩu đã đăng ký sẵn |
| Giọng đọc lỗi, bot im lặng | Bấm một chip gợi ý để gửi câu hỏi bằng chữ; phiên làm lại từ đầu thường khắc phục được |

**Nên quay sẵn một video 2–3 phút** chạy trọn kịch bản trên máy thật trước buổi bảo vệ, để có phương án cuối cùng khi mạng hội trường hỏng.

## 4. Lệnh vận hành

Sao lưu CSDL production về máy (chạy từ thư mục `Do-an-2026`):

```bash
H=$(python -c "import json; c=json.load(open('ec2-config/config.json')); print(c['username']+'@'+c['host'])")
ssh -i ec2-config/sonktx001-sg.pem $H "docker exec voicebot-postgres-1 sh -c 'pg_dump -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -Fc'" > ec2-config/backups/voicebot-$(date +%Y%m%d-%H%M).dump
```

Khôi phục khi cần (cẩn thận: ghi đè dữ liệu hiện tại):

```bash
ssh -i ec2-config/sonktx001-sg.pem $H "docker exec -i voicebot-postgres-1 sh -c 'pg_restore -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" --clean --if-exists'" < ec2-config/backups/<tệp>.dump
```

Xem trạng thái nhanh: `ssh ... "docker ps --format '{{.Names}} {{.Status}}'"`; xem log lỗi: `docker logs --tail 100 voicebot-backend-1`.

## 5. Sau khi bảo vệ

Đổi các khoá đã dùng trong quá trình phát triển: khoá Gemini, khoá Resend, token Cloudflare Tunnel, khoá SSH của máy chủ.

## 6. Xưng hô theo hồ sơ (điểm cộng khi demo)

Khi đăng ký (hoặc ở màn "Làm quen nhé" cho tài khoản Google và tài khoản cũ), người dùng chọn năm sinh bằng bánh xe và giới tính. Bot đóng vai hướng dẫn viên nữ trẻ và xưng hô như người Việt ngoài đời. Trong phần Tài khoản, mục "Cách xưng hô" cho sửa lại; mỗi phiên mới lấy hồ sơ mới.

| Tuổi | Nam | Nữ | Bot tự xưng |
|---|---|---|---|
| dưới 18 | em | em | chị |
| 18–30 | bạn | bạn | mình |
| 31–44 | anh | chị | em |
| 45–64 | chú | cô | cháu |
| 65 trở lên | ông | bà | cháu |

Chọn "Không muốn nói" thì "mình – bạn" ở mọi tuổi. Đã thử trên server thật ngày 05/12: 7/7 tổ hợp đúng. Gợi ý demo: sửa hồ sơ từ 22 tuổi sang 40 tuổi nam trong màn Tài khoản, rồi hỏi một câu để hội đồng nghe bot đổi sang "em – anh".
