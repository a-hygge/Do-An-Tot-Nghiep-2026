# Đồ án tốt nghiệp: VietCuE

Mã nguồn LaTeX của quyển đồ án. Bản PDF đã biên dịch: `DATN_VietCuE.pdf`.

## Biên dịch

- **Overleaf:** tải cả thư mục lên, chọn Menu → Compiler → **XeLaTeX**, Main document = `main.tex`.
  Overleaf không có Times New Roman nên sẽ tự dùng TeX Gyre Termes (phông Times tương đương).
- **Máy cá nhân:** `latexmk -xelatex main.tex`, hoặc `tectonic -X compile main.tex`.
  Tài liệu tham khảo dùng biblatex với `backend=bibtex`, không cần biber.

## Cấu trúc

| Tệp | Nội dung |
|---|---|
| `main.tex` | Preamble, thông tin đồ án (tên đề tài, GVHD, sinh viên, MSSV) ở đầu tệp |
| `chapters/00_cover.tex` | Trang bìa |
| `chapters/00_front.tex` | Lời cảm ơn, nhận xét, mục lục, danh mục viết tắt / thuật ngữ / hình / bảng |
| `chapters/01_gioi_thieu.tex` … `05_ket_luan.tex` | Năm chương |
| `chapters/06_phu_luc.tex` | Phụ lục A–E |
| `references.bib` | Tài liệu tham khảo |
| `figures/` | Logo PTIT và hai hình kết quả (vector) |

## Việc cần bổ sung

- MSSV của Ngô Đức Sơn (`\MSSVc` trong `main.tex`, đang để `[MSSV]` màu đỏ).
- Ngày ký ở Lời cảm ơn và trang Nhận xét.
