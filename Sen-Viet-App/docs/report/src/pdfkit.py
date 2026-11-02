"""Bộ dựng PDF dùng chung cho báo cáo: phông Times New Roman, kiểu chữ, bảng, hình, mục lục, chân trang."""
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, CondPageBreak, Frame, Image, KeepTogether, ListFlowable, ListItem, NextPageTemplate,
    PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

FONTS = "C:/Windows/Fonts/"
pdfmetrics.registerFont(TTFont("TNR", FONTS + "times.ttf"))
pdfmetrics.registerFont(TTFont("TNR-B", FONTS + "timesbd.ttf"))
pdfmetrics.registerFont(TTFont("TNR-I", FONTS + "timesi.ttf"))
pdfmetrics.registerFont(TTFont("TNR-BI", FONTS + "timesbi.ttf"))
pdfmetrics.registerFont(TTFont("MONO", FONTS + "cour.ttf"))
pdfmetrics.registerFont(TTFont("MONO-B", FONTS + "courbd.ttf"))
pdfmetrics.registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")
pdfmetrics.registerFontFamily("MONO", normal="MONO", bold="MONO-B", italic="MONO", boldItalic="MONO-B")

GREEN = colors.HexColor("#2F7D68")
PRIMARY = colors.HexColor("#3F8F7A")
TINT = colors.HexColor("#E3F3EA")
TEXT = colors.HexColor("#1F2D2A")
MUTED = colors.HexColor("#5F7A70")
LINE = colors.HexColor("#B9D6CB")
LOTUS = colors.HexColor("#EF8FA5")

PAGE_W, PAGE_H = A4
MARGIN_L, MARGIN_R, MARGIN_T, MARGIN_B = 3.0 * cm, 2.0 * cm, 2.3 * cm, 2.2 * cm
TEXT_W = PAGE_W - MARGIN_L - MARGIN_R

BODY = 11.5
S = {
    "body": ParagraphStyle("body", fontName="TNR", fontSize=BODY, leading=BODY * 1.38, alignment=TA_JUSTIFY,
                           textColor=TEXT, spaceAfter=5),
    "bodyl": ParagraphStyle("bodyl", fontName="TNR", fontSize=BODY, leading=BODY * 1.38, alignment=TA_LEFT, textColor=TEXT),
    "h1": ParagraphStyle("h1", fontName="TNR-B", fontSize=17, leading=22, textColor=GREEN, spaceBefore=0, spaceAfter=12),
    "h2": ParagraphStyle("h2", fontName="TNR-B", fontSize=13.5, leading=18, textColor=GREEN, spaceBefore=11, spaceAfter=4,
                         keepWithNext=1),
    "h3": ParagraphStyle("h3", fontName="TNR-BI", fontSize=12, leading=16, textColor=TEXT, spaceBefore=6, spaceAfter=2,
                         keepWithNext=1),
    "front": ParagraphStyle("front", fontName="TNR-B", fontSize=16, leading=20, textColor=GREEN, spaceAfter=8,
                            alignment=TA_CENTER),
    "figcap": ParagraphStyle("figcap", fontName="TNR-I", fontSize=11, leading=14.5, alignment=TA_CENTER, textColor=MUTED,
                             spaceBefore=3, spaceAfter=9),
    "tabcap": ParagraphStyle("tabcap", fontName="TNR-I", fontSize=11, leading=14.5, alignment=TA_CENTER, textColor=MUTED,
                             spaceBefore=6, spaceAfter=3, keepWithNext=1),
    "cell": ParagraphStyle("cell", fontName="TNR", fontSize=10.5, leading=13.2, textColor=TEXT),
    "cellb": ParagraphStyle("cellb", fontName="TNR-B", fontSize=10.5, leading=13.2, textColor=TEXT),
    "cellc": ParagraphStyle("cellc", fontName="TNR", fontSize=10.5, leading=13.2, textColor=TEXT, alignment=TA_CENTER),
    "note": ParagraphStyle("note", fontName="TNR-I", fontSize=10.5, leading=13.5, textColor=MUTED, spaceAfter=6),
    "ref": ParagraphStyle("ref", fontName="TNR", fontSize=11.5, leading=15.5, alignment=TA_LEFT, leftIndent=22,
                          firstLineIndent=-22, spaceAfter=4, textColor=TEXT),
    "toc1": ParagraphStyle("toc1", fontName="TNR-B", fontSize=11.5, leading=13.4, leftIndent=0, spaceBefore=1.5, textColor=TEXT),
    "toc2": ParagraphStyle("toc2", fontName="TNR", fontSize=10.5, leading=11.8, leftIndent=16, textColor=TEXT),
    "tocf": ParagraphStyle("tocf", fontName="TNR", fontSize=10.5, leading=12.2, leftIndent=0, textColor=TEXT),
}


def P(text: str, style: str = "body") -> Paragraph:
    return Paragraph(text, S[style])


def H1(text: str, hard: bool = False) -> list:
    return [PageBreak() if hard else CondPageBreak(9.5 * cm), Paragraph(text, S["h1"])]


def H2(text: str) -> Paragraph:
    return Paragraph(text, S["h2"])


def H3(text: str) -> Paragraph:
    return Paragraph(text, S["h3"])


def bullets(items: list[str], style: str = "body") -> ListFlowable:
    return ListFlowable(
        [ListItem(Paragraph(t, S[style]), leftIndent=16, bulletColor=PRIMARY) for t in items],
        bulletType="bullet", start="•", leftIndent=16, bulletFontName="TNR", bulletFontSize=11,
    )


def numbered(items: list[str], style: str = "body") -> ListFlowable:
    return ListFlowable(
        [ListItem(Paragraph(t, S[style]), leftIndent=18) for t in items],
        bulletType="1", bulletFormat="%s.", leftIndent=18, bulletFontName="TNR", bulletFontSize=11.5,
    )


def table(rows: list[list[str]], widths: list[float], caption: str | None = None, header: bool = True,
          align_center_cols: tuple[int, ...] = (), repeat: bool = True) -> list:
    """Bảng: hàng đầu là tiêu đề. widths là tỉ lệ (tổng bất kỳ), được co về bề rộng văn bản."""
    total = sum(widths)
    col_w = [TEXT_W * w / total for w in widths]
    data = []
    for r, row in enumerate(rows):
        cells = []
        for c, cell in enumerate(row):
            if r == 0 and header:
                style = "cellb"
            elif c in align_center_cols:
                style = "cellc"
            else:
                style = "cell"
            cells.append(Paragraph(cell, S[style]))
        data.append(cells)
    t = Table(data, colWidths=col_w, repeatRows=1 if (header and repeat) else 0)
    cmds = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]
    if header:
        cmds += [("BACKGROUND", (0, 0), (-1, 0), TINT), ("LINEBELOW", (0, 0), (-1, 0), 1, PRIMARY)]
    t.setStyle(TableStyle(cmds))
    out: list = []
    if caption:
        out.append(Paragraph(caption, S["tabcap"]))
    out.append(t)
    out.append(Spacer(1, 8))
    return out


def figure(path: Path, caption: str, max_w: float = 16.0, max_h: float = 11.0) -> KeepTogether:
    with PILImage.open(path) as im:
        w, h = im.size
    scale = min(max_w * cm / w, max_h * cm / h)
    img = Image(str(path), width=w * scale, height=h * scale)
    img.hAlign = "CENTER"
    return KeepTogether([img, Paragraph(caption, S["figcap"])])


class ReportDoc(BaseDocTemplate):
    def __init__(self, filename: str, **kw) -> None:
        super().__init__(filename, pagesize=A4, leftMargin=MARGIN_L, rightMargin=MARGIN_R, topMargin=MARGIN_T,
                         bottomMargin=MARGIN_B, **kw)
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="main",
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        cover_frame = Frame(2.2 * cm, 1.8 * cm, PAGE_W - 4.4 * cm, PAGE_H - 3.6 * cm, id="cover",
                            leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([
            PageTemplate(id="cover", frames=[cover_frame], onPage=self._cover_page),
            PageTemplate(id="main", frames=[frame], onPage=self._main_page),
        ])
        self._bm = 0

    @staticmethod
    def _cover_page(canvas, doc) -> None:
        canvas.saveState()
        canvas.setStrokeColor(PRIMARY)
        canvas.setLineWidth(2.2)
        canvas.rect(1.4 * cm, 1.2 * cm, PAGE_W - 2.8 * cm, PAGE_H - 2.4 * cm)
        canvas.setLineWidth(0.6)
        canvas.rect(1.6 * cm, 1.4 * cm, PAGE_W - 3.2 * cm, PAGE_H - 2.8 * cm)
        canvas.restoreState()

    @staticmethod
    def _main_page(canvas, doc) -> None:
        canvas.saveState()
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.6)
        canvas.line(MARGIN_L, PAGE_H - 1.75 * cm, PAGE_W - MARGIN_R, PAGE_H - 1.75 * cm)
        canvas.setFont("TNR-I", 9.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN_L, PAGE_H - 1.6 * cm, "Báo cáo đồ án tốt nghiệp  |  Sen Việt: trợ lý giọng nói về văn hoá, lịch sử, pháp luật Việt Nam")
        canvas.line(MARGIN_L, 1.55 * cm, PAGE_W - MARGIN_R, 1.55 * cm)
        canvas.setFont("TNR", 10.5)
        canvas.setFillColor(TEXT)
        canvas.drawRightString(PAGE_W - MARGIN_R, 1.0 * cm, f"{doc.page}")
        canvas.restoreState()

    def beforeDocument(self) -> None:
        self._bm = 0  # đặt lại mỗi lượt dựng để khoá đánh dấu không đổi giữa các lượt (multiBuild)

    def afterFlowable(self, flowable) -> None:
        if not isinstance(flowable, Paragraph):
            return
        name = flowable.style.name
        text = flowable.getPlainText()
        if name in ("h1", "front", "h2"):
            level = 1 if name == "h2" else 0
            key = f"bm{self._bm}"
            self._bm += 1
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level, closed=False)
            if name != "front":
                self.notify("TOCEntry", (level, text, self.page, key))
        elif name == "figcap":
            self.notify("TOCFigure", (0, text, self.page))
        elif name == "tabcap":
            self.notify("TOCTable", (0, text, self.page))


class KindTOC(TableOfContents):
    """Mục lục chỉ nhận một loại sự kiện (TOCEntry, TOCFigure, TOCTable) để có thể có nhiều mục lục."""

    def __init__(self, kind: str, **kw) -> None:
        super().__init__(**kw)
        self.kind = kind

    def notify(self, kind, stuff) -> None:
        if kind == self.kind:
            self.addEntry(*stuff)


def toc(style: str, levels: int, kind: str) -> TableOfContents:
    t = KindTOC(kind)
    t.dotsMinLevel = 0
    t.levelStyles = [S[style]] if levels == 1 else [S["toc1"], S["toc2"]]
    return t


# ---------------------------------------------------------------------------------------------------------------
# Ghi lại cấu trúc nội dung (MODEL) khi dựng story, để bản DOCX dựng từ cùng một nguồn nội dung với bản PDF.
# Các hàm dưới đây bọc các hàm cùng tên ở trên: vừa trả về flowable của reportlab, vừa ghi một bản ghi vào MODEL.
# ---------------------------------------------------------------------------------------------------------------
MODEL: list[dict] = []
_P, _H1, _H2, _H3, _bullets, _numbered, _table, _figure = P, H1, H2, H3, bullets, numbered, table, figure


def P(text: str, style: str = "body") -> Paragraph:  # noqa: N802
    MODEL.append({"t": "p", "text": text, "style": style})
    return _P(text, style)


def H1(text: str, hard: bool = False) -> list:  # noqa: N802
    MODEL.append({"t": "h1", "text": text})
    return _H1(text, hard)


def H2(text: str) -> Paragraph:  # noqa: N802
    MODEL.append({"t": "h2", "text": text})
    return _H2(text)


def H3(text: str) -> Paragraph:  # noqa: N802
    MODEL.append({"t": "h3", "text": text})
    return _H3(text)


def bullets(items: list[str], style: str = "body") -> ListFlowable:
    MODEL.append({"t": "bullets", "items": items})
    return _bullets(items, style)


def numbered(items: list[str], style: str = "body") -> ListFlowable:
    MODEL.append({"t": "numbered", "items": items})
    return _numbered(items, style)


def table(rows, widths, caption=None, header=True, align_center_cols=(), repeat=True) -> list:
    MODEL.append({"t": "table", "rows": rows, "widths": widths, "caption": caption, "center": list(align_center_cols),
                  "header": header})
    return _table(rows, widths, caption, header, align_center_cols, repeat)


def figure(path: Path, caption: str, max_w: float = 16.0, max_h: float = 11.0) -> KeepTogether:
    with PILImage.open(path) as im:
        w, h = im.size
    scale = min(max_w * cm / w, max_h * cm / h)
    MODEL.append({"t": "figure", "path": str(path), "caption": caption, "w_cm": w * scale / cm, "h_cm": h * scale / cm})
    return _figure(path, caption, max_w, max_h)


def FRONT(text: str) -> Paragraph:  # noqa: N802
    MODEL.append({"t": "front", "text": text})
    return Paragraph(text, S["front"])


def SIGN(text: str) -> Paragraph:  # noqa: N802
    MODEL.append({"t": "sign", "text": text})
    return Paragraph(text, ParagraphStyle("ack", parent=S["bodyl"], fontName="TNR-I", alignment=2))


def REF(n: int, text: str) -> Paragraph:  # noqa: N802
    MODEL.append({"t": "ref", "n": n, "text": text})
    return Paragraph(f"[{n}]&nbsp;&nbsp;{text}", S["ref"])
