# Sơ đồ UML của báo cáo

21 sơ đồ PlantUML, một tệp một sơ đồ. Tên tệp cho biết loại sơ đồ theo Visual Paradigm:

| Tiền tố | Loại | Tệp |
|---|---|---|
| `h` | Use Case | h01 tổng quan, h02 tài khoản, h03 trò chuyện, h04 lịch sử và hồ sơ |
| `k` | Component | k01 kiến trúc |
| `c` | Class | c01 lớp thực thể, c02 CSDL quan hệ, c03 lớp chi tiết máy chủ, c04 lớp chi tiết Android |
| `a` | Activity | a01 đăng ký, a02 đăng nhập, a03 hỏi đáp, a04 ghi nhớ |
| `s` | Sequence | s01 đăng ký, s02 đăng nhập, s03 hỏi đáp có tra cứu, s04 có web search, s05 ngắt lời, s06 lịch sử |
| `t` | State Machine | t01 trạng thái phiên |
| `d` | Deployment | d01 triển khai |

## Quy ước để nhập được vào Visual Paradigm (PlantUML-VP-Plugin)

- `@startuml` để trơn, không có tên phía sau; mỗi tệp một sơ đồ.
- Use case phải có `actor`; component dùng `component`; triển khai dùng `node` và `artifact`.
- Lớp: dùng chú thích riêng (`<<Service>>`, `<<Entity>>`) thay cho `<<control>>`, `<<entity>>`; phương thức viết không kèm kiểu.
- Hoạt động: không dùng `[ ] | { }` trong nhãn.
- CSDL vẽ bằng lớp có `<<table>>` (plugin không có bộ nhập ER).

## Dựng lại

Ảnh cho báo cáo (cần Java; dùng JRE và `plantuml.jar` kèm plugin của Visual Paradigm):

```
java -Dfile.encoding=UTF-8 -jar plantuml.jar -charset UTF-8 -config vp_style.cfg -tpng -o ../diagrams/uml *.puml
```

`vp_style.cfg` chỉ chứa thông số tô màu và cỡ chữ để ảnh giống kiểu Visual Paradigm (nền xanh, viền mảnh); các tệp `.puml` không cần nó nên vẫn nhập sạch vào Visual Paradigm.

Project `.vpp`: chạy `tools/vp-import/build_vpp.ps1` (xem README của báo cáo). Ảnh xuất bằng dòng lệnh từ Visual Paradigm bản dùng thử có chữ mờ "evaluation copy" và bố cục bị dồn, nên không dùng làm hình báo cáo; hãy mở project trong giao diện, bố cục lại (Diagram > Layout) rồi chụp.
