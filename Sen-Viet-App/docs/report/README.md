# Báo cáo đồ án (PDF và DOCX)

- `bao-cao-sen-viet.pdf`: báo cáo hoàn chỉnh (bìa, mục lục, 6 chương; cấu trúc theo báo cáo mẫu của trường: phân tích yêu cầu bằng UML, thiết kế hệ thống, kết quả xây dựng, đánh giá).
- `bao-cao-sen-viet.docx`: cùng nội dung, dùng để chỉnh sửa trong Word (khoảng 25 trang). Mở lần đầu Word sẽ hỏi cập nhật các trường: chọn **Có** để điền số trang cho mục lục, danh mục hình và bảng (hoặc bấm phải vào mục lục, chọn Cập nhật trường). Tiêu đề dùng kiểu Heading 1–3, chú thích hình và bảng dùng kiểu riêng nên sửa và thêm hình bảng rồi cập nhật trường là xong.
- `src/`: mã dựng báo cáo. Một nguồn nội dung (`build_report.py`) cho cả hai bản: bản PDF dựng bằng `reportlab`, bản DOCX dựng bằng `docx` (npm) từ tệp cấu trúc JSON do `build_report.py` xuất ra.
  - `gen_diagrams.py` (không còn dùng trong báo cáo hiện tại, thay bằng `src/uml/`) sinh bốn sơ đồ `.drawio` trong `src/diagrams/` (xuất PNG bằng draw.io, Docker `rlespinasse/drawio-desktop-headless`, chạy với `--shm-size=1g`).
  - `make_figures.py` vẽ biểu đồ từ `backend/eval/results/*.json`.
  - `make_screens.py` ghép ảnh chụp màn hình (ảnh gốc chụp bằng adb không đưa vào kho vì có thông tin cá nhân); hình đã ghép nằm trong `src/figs/`.
  - Dựng PDF và xuất cấu trúc (chạy trong `src/`): `python build_report.py figs diagrams ../bao-cao-sen-viet.pdf model.json`.
  - Dựng DOCX: `npm install docx` rồi `node build_docx.js model.json . ../bao-cao-sen-viet.docx`.
- Thông tin trang bìa (tên, MSSV, lớp, trường, khoa, giảng viên hướng dẫn, niên khoá) và lời cảm ơn để chỗ trống: với bản DOCX sửa thẳng trong Word; muốn dựng lại cả hai bản thì sửa trong `build_report.py` (nội dung) và `build_docx.js` (bìa).

## Sơ đồ UML (kiểu Visual Paradigm)

- `src/uml/*.puml`: 21 sơ đồ PlantUML (use case ×4, lớp ×4, CSDL, kiến trúc thành phần, hoạt động ×4, tuần tự ×6, trạng thái, triển khai), viết theo ràng buộc của PlantUML-VP-Plugin (`@startuml` không tên, chỉ ký hiệu UML chuẩn, không kiểu trong chữ ký phương thức). `src/uml/vp_style.cfg` là cấu hình tô xanh giống Visual Paradigm.
- `src/diagrams/uml/*.png`: ảnh render từ các `.puml` bằng `plantuml.jar` của plugin (`java -jar plantuml.jar -charset UTF-8 -config vp_style.cfg -tpng -o ../diagrams/uml *.puml`); báo cáo đang dùng các ảnh này. Muốn dùng ảnh chụp từ Visual Paradigm thật thì ghi đè đúng tên tệp PNG rồi dựng lại báo cáo.
- `tools/vp-import/build_vpp.ps1`: nhập toàn bộ `.puml` vào một project `.vpp` bằng dòng lệnh (`Plugin.bat`). Bố cục sơ đồ trong `.vpp` tạo bằng dòng lệnh bị dồn lại, nên mở bằng Visual Paradigm rồi chọn Diagram > Layout (hoặc nhập trực tiếp từ giao diện: Project > Import > PlantUML).

## Bản theo format mẫu của trường (XeLaTeX)

- `bao-cao-sen-viet-mau-truong.pdf`: cùng nội dung báo cáo nhưng dàn trang theo file mẫu của trường `reference/mau-tham-khao.pdf` (A4, lề 3/2/2/2 cm, Times 13 pt, giãn dòng 1,5, tiêu đề đậm nghiêng đánh số 1 / 1.1 / 1.1.1, chú thích bảng ở trên và hình ở dưới, hình và bảng đánh số liên tục). 33 trang: bìa, phần đầu i–vi, thân 1–26.
- Mã dựng nằm trong `src/latex/`: `model.json` (nội dung, xuất từ `build_report.py`), `build_latex.py` (sinh `report.tex`), `preamble.tex` (format), `Dockerfile` + `build.sh`/`build.ps1` (dựng bằng XeLaTeX trong Docker), `check_format.py` (đo PDF so với số đo của file mẫu), `SPEC.md` (đặc tả format). Dựng lại: chạy `bash src/latex/build.sh` (cần Docker Desktop đang chạy). Sửa nội dung: sửa `build_report.py`, xuất lại `model.json`, rồi dựng lại.
- Bìa và lời cảm ơn vẫn để trống tên, MSSV, lớp, trường, khoa, GVHD, niên khoá: sửa trong `build_latex.py` (hoặc trong `report.tex` rồi biên dịch lại).
- Cập nhật 2026-12-07: bổ sung mục tìm kiếm web khi knowledge base không có kết quả (mục 5.8) và mục chi phí vận hành (mục 4.5), đồng bộ thuật ngữ "knowledge base", đồng bộ thuật ngữ tiếng Anh (prompt, embedding, retrieval, reranking, tool, web search) và dựng lại cả ba bản báo cáo (PDF reportlab 28 trang, PDF mẫu trường 36 trang: bìa, phần đầu i–vi, thân 1–29).
