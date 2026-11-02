# Dựng báo cáo theo format mẫu của trường (XeLaTeX)

**Mục tiêu:** dựng lại báo cáo đồ án "Sen Việt" thành một PDF có **format giống hệt** file mẫu
`docs/report/reference/mau-tham-khao.pdf` (do trường yêu cầu; file mẫu sinh bằng XeLaTeX + hyperref,
font TeX Gyre Termes, 35 trang, chỉ gồm một chương "5 TRIỂN KHAI HỆ THỐNG ..."). Nội dung lấy từ
`model.json` (cấu trúc nội dung của báo cáo hiện có), KHÔNG lấy nội dung của file mẫu. Chỉ cần giống
**format**; số mục/nội dung khác nhau là bình thường.

**Đầu ra:** `docs/report/bao-cao-sen-viet-mau-truong.pdf` (khổ A4).

## Quy tắc làm việc
- Chỉ TẠO file mới trong `docs/report/src/latex/` và PDF đầu ra ở trên. KHÔNG sửa `build_report.py`,
  `pdfkit.py`, `build_docx.js`, `bao-cao-sen-viet.pdf/.docx`, `model.json`. KHÔNG commit git.
- Dựng bằng XeLaTeX trong Docker (máy chưa có LaTeX). Nếu `docker info` lỗi vì Docker Desktop tắt:
  chạy PowerShell `Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"` rồi poll `docker info`
  (tối đa ~3 phút). Tạo image từ `debian:bookworm-slim` (hoặc tương đương) bằng `Dockerfile` trong thư mục này:
  `apt-get install --no-install-recommends texlive-xetex texlive-latex-recommended texlive-latex-extra
  texlive-fonts-recommended texlive-plain-generic tex-gyre lmodern fonts-lmodern fontconfig` (+ gói khác nếu thiếu).
  Chạy container với `MSYS_NO_PATHCONV=1`, mount thư mục `docs/report/src` thành `/work`, biên dịch trong `/work/latex`
  (ảnh nằm ở `../figs/` và `../diagrams/`).
- Khi gặp kết quả bất ngờ (gói thiếu, glyph thiếu, lỗi biên dịch): sửa tiếp nếu là lỗi dựng; nếu là mâu thuẫn với
  spec này thì DỪNG và báo lỗi chính xác.
- Đo file mẫu bằng PyMuPDF (`C:\Users\ngoso\AppData\Local\Programs\Python\Python312\python -I -X utf8`, có sẵn `fitz`,
  `pdfplumber`, `PIL`) để hiệu chỉnh: `page.get_text("dict")` cho span (`origin[1]` = baseline, `size`, `font`),
  `page.get_drawings()` cho đường kẻ bảng, `get_text("dict")` block type 1 cho ảnh. Python đó KHÔNG có reportlab
  (không cần).

## Thông số format (đã đo từ file mẫu; đơn vị bp = PDF point, 1 TeX pt = 1,00375 bp)
**Trang.** A4 (595.28 × 841.89). Lề trái 3 cm (x=85.0), phải 2 cm (chữ kết thúc x=538.6), trên 2 cm (56.7),
dưới 2 cm (chữ tối đa tới y≈785). Không header. Số trang **giữa chân trang**, cỡ chữ thân, baseline y=815.1
(footskip ≈ 30 pt). Baseline dòng đầu của trang thường: y≈68.6 (topskip ≈ 12 pt).
**Văn bản thân.** TeX Gyre Termes (Times), 13 pt TeX (đo ra 12.95 bp), canh đều hai bên, có ngắt từ (mẫu dùng
mẫu ngắt từ tiếng Anh, vd "STUDYS-PACE"), thụt dòng đầu đoạn 1 cm (28.4 bp), KHÔNG cách đoạn, khoảng cách
dòng (baseline-to-baseline) **19.4 bp** (≈ giãn 1,5). Câu dẫn in đậm đầu đoạn ("**Mục đích.** …") là chữ đậm thường
(không nghiêng). Mã/định danh inline dùng Latin Modern Mono (`\texttt`, nhỏ hơn chữ thân một chút).
**Tiêu đề** (tất cả TeX Gyre Termes **đậm nghiêng**, căn trái, số + khoảng 1 em + tiêu đề, xuống dòng thì thụt treo
theo vị trí tiêu đề; KHÔNG dùng chữ "CHƯƠNG"):
- Cấp 1 `\section`: "5␣␣TRIỂN KHAI …" **IN HOA**, 18 pt TeX (17.93 bp); dòng thứ hai cách dòng đầu 27.4 bp; baseline dòng đầu ở y=75.9
  khi đứng đầu trang. Mỗi chương bắt đầu trang mới.
- Cấp 2 `\subsection`: "5.1␣␣Giới thiệu …" 16 pt TeX (15.94 bp). Cấp 3 `\subsubsection`: "5.2.1␣␣…" 14 pt TeX (13.95 bp).
- Khoảng cách baseline→baseline đã đo: đoạn thân → cấp 2 = **43.9**; cấp 2 → cấp 3 = **32.9**; cấp 3 → đoạn thân = **28.2**;
  cấp 2 → đoạn thân = **28.2**; (dòng cuối cấp 1) → cấp 2 = **40.0**; đáy bảng (đường kẻ cuối) → cấp 2 = **44.1**;
  dòng chú thích hình → cấp 3 = **44.2**.
**Hình.** Ảnh căn giữa, không float (đặt đúng chỗ, hình + chú thích không bị tách trang). Chú thích **bên dưới**, căn giữa,
chữ thân thường 13 pt: "Hình 7: Sơ đồ …" (dấu hai chấm, KHÔNG dấu chấm; đánh số **liên tục toàn tài liệu**: Hình 1, Hình 2, …).
Đáy ảnh → baseline chú thích = **29.4**; baseline chú thích → baseline đoạn thân kế tiếp = **37.8**.
Ảnh tối đa rộng 16 cm (= bề rộng chữ) và cao ≤ 17 cm, giữ tỉ lệ; dùng `w_cm`/`h_cm` trong model làm kích thước mong muốn
(không phóng to quá).
**Bảng.** Dùng `longtable`, **chú thích phía TRÊN**, căn giữa, chữ thường cỡ 10.79 bp: "Bảng 3: Yêu cầu chức năng"
(đánh số liên tục toàn tài liệu). Chú thích → đường kẻ trên của bảng: baseline cách đường kẻ trên **18.6**; đoạn thân (dòng cuối) → baseline chú thích **28.2**.
Bảng có **lưới đầy đủ** (mọi viền ô, nét 0.4 pt), hàng tiêu đề **chữ đậm** (cùng lưới), chữ trong bảng 10.79 bp (bảng
rộng nhiều cột/chữ dài như bảng API có thể giảm xuống 8.63 bp), giãn dòng trong ô **16.1 bp**, ô căn trên, p-column canh đều, lề ngang
trong ô ≈ 3.3 bp, KHÔNG thêm đệm dọc (chiều cao hàng = n × 16.1 + 0.2 đường kẻ; baseline dòng đầu cách đường kẻ trên 11.3 bp).
Tổng bề rộng bảng ≈ 445.9 bp, căn giữa trong vùng chữ (lệch vào 3.9 bp mỗi bên); bề rộng cột theo tỉ lệ `widths` trong model.
Bảng dài ngắt trang được, **lặp lại hàng tiêu đề** ở đầu trang tiếp theo (trang tiếp theo không có đường kẻ trên của hàng tiêu đề lặp).
Số liệu căn giữa ở các cột có chỉ số trong `center` của model.
**Danh sách.** `itemize`/`enumerate` gọn (itemsep 0), lùi trái ≈ 1 cm, cùng font/giãn dòng thân.
**Phong cách `note` (4 đoạn):** cỡ 10.79 bp, giãn dòng 16.1 bp, không thụt đầu dòng.
**Chữ cái màu:** toàn bộ chữ ĐEN (mẫu không có màu); liên kết hyperref ẩn màu (`hidelinks`), vẫn có đánh dấu (bookmarks) PDF.

## Chuyển đổi nội dung từ `model.json`
Danh sách phẳng các phần tử `t`: `front, h1, h2, h3, p (style body|note), bullets, numbered, table, figure, ref, sign`.
- Đánh dấu inline trong chuỗi: `<b>…</b>`, `<i>…</i>`, `<font name='MONO'>…</font>` → `\textbf`, `\textit`, `\texttt`.
  Thoát ký tự đặc biệt LaTeX (`& % $ # _ { } ~ ^ \`) ở chuỗi thường, nhớ cả trong ô bảng và `\texttt`. Thực thể HTML (`&amp;`, `&nbsp;`, `&lt;`…) nếu có thì giải mã.
  Dấu nháy thẳng `"…"` đổi thành “…”. Quét mọi ký tự Unicode trong model; ký tự TeX Gyre Termes không có (vd → ≥ ≤ ≈ ×) phải hiển thị được
  (map bằng `\newunicodechar`/font dự phòng; KHÔNG để ô trống).
- `h1`: bỏ tiền tố `CHƯƠNG n. ` rồi đưa vào `\section{…}` (số tự sinh: 1, 2, …; tiêu đề in hoa). `TÀI LIỆU THAM KHẢO` và `PHỤ LỤC. …`
  là cấp 1 **không đánh số** (`\section*` + vào mục lục). `h2`: bỏ tiền tố `n.m. ` → `\subsection{…}`; các `h2` kiểu `A. …`, `B. …` trong phụ lục: giữ chữ cái, không đánh số.
  `h3` (chưa có số trong model) → `\subsubsection{…}` đánh số tự động (vd 3.4.1).
- `front` (LỜI CẢM ƠN, TÓM TẮT, ABSTRACT, MỤC LỤC, DANH MỤC HÌNH, DANH MỤC BẢNG): tiêu đề cấp 1 không số, cùng kiểu chữ cấp 1.
  MỤC LỤC/DANH MỤC HÌNH/DANH MỤC BẢNG sinh bằng `\tableofcontents` (đến cấp 3), `\listoffigures`, `\listoftables`, cùng font/cỡ thân,
  dòng chấm dẫn tới số trang bên phải; mục cấp 1 đậm.
- `figure`: bỏ nhãn cũ ("Hình 3.1. ") khỏi `caption`, `\caption` đánh số lại liên tục. `table` tương tự ("Bảng 2.1. " → số liên tục; "Bảng A.1." cũng đổi thành số liên tục).
  **Cập nhật mọi chỗ tham chiếu trong văn bản** ("Hình 3.2", "Bảng 4.1"… xuất hiện trong `p`) sang số mới theo ánh xạ nhãn cũ → mới.
- `ref`: danh mục tài liệu tham khảo "[n]␣text", thụt treo ≈ 1 cm, cùng cỡ thân. `sign`: đoạn nghiêng căn phải.
- `bullets`/`numbered`: danh sách như trên.
- **Bìa:** viết tay trong script (trang đầu, KHÔNG số trang), nội dung theo phần BÌA của `build_report.py` (dòng 16–47: trường, khoa, tên đồ án
  "SEN VIỆT …", ảnh `figs/cover_mascot.png` nhỏ ở giữa, bảng thông tin sinh viên/GVHD với dấu chấm để trống, "......, tháng 12 năm 2026"),
  nhưng toàn chữ đen, Times, căn giữa. Trang tiếp theo: LỜI CẢM ƠN, TÓM TẮT + ABSTRACT, các mục lục — đánh số trang **la mã thường** (i, ii, …);
  từ Chương 1 đánh số **ả rập từ 1**.
- Metadata PDF: title = "Sen Việt: trợ lý giọng nói hỏi đáp văn hoá, lịch sử, pháp luật Việt Nam", subject "Báo cáo đồ án tốt nghiệp".
- Tên nhãn: `\figurename`=Hình, `\tablename`=Bảng (không cần babel/polyglossia; nếu dùng thì ngôn ngữ ngắt từ giữ như mẫu).

## Sản phẩm cần có (trong `docs/report/src/latex/`)
1. `Dockerfile` và `build.sh` (Git Bash) *hoặc* `build.ps1`: dựng image nếu chưa có, chạy `xelatex` (≥2 lần để mục lục/danh mục đúng; dùng `latexmk` nếu tiện),
   chép PDF ra `docs/report/bao-cao-sen-viet-mau-truong.pdf`. Lệnh duy nhất dựng lại toàn bộ từ `model.json`.
2. `build_latex.py` (chạy bằng Python 3 hệ thống Python312, chỉ dùng thư viện chuẩn): đọc `model.json` → ghi `report.tex` (+ `preamble.tex` nếu tách).
3. `check_format.py`: dùng PyMuPDF đo PDF đầu ra và in bảng PASS/FAIL so với các chỉ số mục tiêu ở trên
   (lề/vị trí chữ, cỡ chữ thân/tiêu đề/chú thích, giãn dòng 19.4, thụt đầu dòng 28.4, baseline số trang 815.1, các khoảng cách tiêu đề, khoảng cách ảnh→chú thích 29.4,
   chú thích bảng→bảng, bề rộng bảng 445.9, số trang, font nhúng chỉ Termes + LMMono, không có glyph .notdef). Dung sai ±0.6 bp ở khoảng cách,
   ±0.2 bp ở cỡ chữ. Đo trên chính PDF mẫu cho các chỉ số tương ứng nếu muốn đối chứng.
4. Không có cảnh báo `Overfull \hbox` lớn hơn 5 pt (nếu có, sửa bằng cách chỉnh ngắt dòng/`\sloppy` cục bộ/`\emergencystretch`).

## Tiêu chí hoàn thành (báo cáo lại cho người điều phối)
- Lệnh build chạy sạch từ đầu; `check_format.py` toàn PASS (liệt kê chỉ số FAIL nếu còn, kèm số đo).
- PDF có bìa, lời cảm ơn, tóm tắt/abstract, mục lục + danh mục hình/bảng đúng số trang, 6 chương, tài liệu tham khảo, phụ lục; số hình/bảng liên tục; không còn nhãn cũ kiểu "Hình 3.1".
- Báo số trang tổng, số trang thân (ả rập), và đường dẫn các file đã tạo. Không in/không commit bất kỳ khóa bí mật nào.

## Bổ sung sau lần kiểm 1
1. **Thụt đầu dòng mọi đoạn thân (`indentfirst`):** dùng gói `indentfirst` cùng `\titlespacing` (không dấu `*`) để mọi đoạn văn bản thân đều thụt đầu dòng 1 cm (28,35 bp), kể cả đoạn đầu tiên ngay sau tiêu đề (`\section`, `\subsection`, `\subsubsection`, và các mục đầu trang như `LỜI CẢM ƠN`, `TÓM TẮT`, `ABSTRACT`), sau bảng và sau chú thích hình. Các đoạn `note`, mục danh sách, bìa, tài liệu tham khảo và mục lục giữ nguyên không thụt đầu dòng.
2. **Giãn cách sau dấu chấm đều (`\frenchspacing`):** bật `\frenchspacing` toàn cục để khoảng trắng sau dấu chấm hết câu đồng đều với khoảng trắng giữa các từ, khớp với file mẫu.
3. **Không để tiêu đề mồ côi cuối trang (`needspace`):** dùng gói `needspace` (qua macro `\headingneedspace` giữ nguyên `\lastskip` khi đủ chỗ); trong `build_latex.py`, nhìn trước phần tử kế tiếp của mỗi tiêu đề (`front`, `h1`, `h2`, `h3`) để chèn ngưỡng không gian tối thiểu: trước bảng giữ tiêu đề + chú thích bảng + hàng tiêu đề + 2 hàng đầu (≥ 130 bp, ước lượng theo chiều cao hàng); trước hình giữ tiêu đề + toàn bộ hình + chú thích; trước đoạn văn/danh sách giữ tiêu đề + tối thiểu 3 dòng (~106 bp).
4. **Chống dòng mồ côi đầu/cuối trang (widows/clubs):** đặt `\widowpenalty=10000`, `\clubpenalty=10000`, `\displaywidowpenalty=10000` và `\@clubpenalty=10000` (để `\@afterheading` không đặt lại `\clubpenalty` sau tiêu đề) để không có dòng đơn lẻ bị bỏ lại ở đầu hoặc cuối trang. `check_format.py` bổ sung 3 kiểm tra PASS/FAIL cho các quy tắc trên và liệt kê các trang không phải trang cuối chương/mục đầu có mức lấp đầy vùng chữ dưới 55%.
