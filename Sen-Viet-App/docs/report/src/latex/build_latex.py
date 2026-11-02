"""Generate report.tex from model.json matching the school XeLaTeX format.

Usage:
    python build_latex.py [model.json] [report.tex]
"""
from __future__ import annotations

import html
import json
import math
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_MODEL = HERE / "model.json"
DEFAULT_OUT = HERE / "report.tex"

# Target total table width matching reference PDF: 445.86 bp = 447.53 TeX pt.
TARGET_TABLE_WIDTH_PT = 447.53
TABCOLSEP_PT = 3.0
ARRAYRULEWIDTH_PT = 0.4

# Regexes for stripping old chapter/figure/table prefixes
RE_H1_PREFIX = re.compile(r"^CHƯƠNG\s+\d+\.\s*", re.IGNORECASE)
RE_H2_NUM_PREFIX = re.compile(r"^\d+\.\d+\.\s*")
RE_H3_NUM_PREFIX = re.compile(r"^\d+\.\d+\.\d+\.\s*")
RE_H2_LETTER_PREFIX = re.compile(r"^([A-Z]\.)\s+(.*)$")
RE_FIG_CAPTION = re.compile(r"^(Hình)\s+([A-Z0-9]+(?:\.[0-9]+)?)\.\s*(.*)$")
RE_TAB_CAPTION = re.compile(r"^(Bảng)\s+([A-Z0-9]+(?:\.[0-9]+)?)\.\s*(.*)$")
# Match figure/table references (case-sensitive 'Hình'/'Bảng' and lowercase 'hình'/'bảng'),
# with optional space(s) before [A-Z0-9]+(\.[0-9]+)*, allowing trailing punctuation such as '.'.
RE_LABEL_REF = re.compile(
    r"(Hình|Bảng|hình|bảng)\s*([A-Z0-9]+(?:\.[0-9]+)*)(?![A-Za-z0-9])"
)

# Inline HTML tag tokenizer (supports <b>, </b>, <i>, </i>, <font name='MONO'>, </font>)
RE_TAG = re.compile(r"(<(?:/)?(?:b|i|font)(?:\s+[^>]*)?>)", re.IGNORECASE)

LATEX_ESCAPES = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def escape_latex(text: str, in_mono: bool = False, break_slashes: bool = False) -> str:
    """Escape LaTeX special characters. In mono spans, handle non-ASCII words cleanly."""
    if in_mono and any(ord(ch) > 127 for ch in text):
        # Wrap whole words containing non-ASCII (e.g. Vietnamese placeholders inside mono)
        # in \textnormal{...} so Latin Modern Mono never hits .notdef or mixed glyphs per word.
        parts = re.split(r"(\s+|[{}\[\]()|:;,])", text)
        rendered: list[str] = []
        for p in parts:
            if not p:
                continue
            if any(ord(ch) > 127 for ch in p):
                rendered.append(r"\textnormal{" + escape_latex(p, in_mono=False, break_slashes=False) + "}")
            else:
                rendered.append(escape_latex(p, in_mono=True, break_slashes=break_slashes))
        return "".join(rendered)

    out: list[str] = []
    n = len(text)
    for i, ch in enumerate(text):
        if ch in LATEX_ESCAPES:
            rep = LATEX_ESCAPES[ch]
            if in_mono and ch == "_":
                rep = r"\_\allowbreak{}"
            out.append(rep)
        elif ch == "/" and (in_mono or (break_slashes and i + 1 < n and text[i + 1].isalpha())):
            out.append(r"/\allowbreak{}")
        else:
            out.append(ch)
    return "".join(out)


def convert_straight_quotes(tokens: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Replace balanced straight double quotes across text tokens with curly quotes."""
    open_quote = True
    result: list[tuple[str, str]] = []
    for kind, val in tokens:
        if kind != "text":
            result.append((kind, val))
            continue
        buf: list[str] = []
        for ch in val:
            if ch == '"':
                buf.append("“" if open_quote else "”")
                open_quote = not open_quote
            else:
                buf.append(ch)
        result.append((kind, "".join(buf)))
    return result


def build_label_map(
    items: list[dict],
) -> tuple[dict[tuple[str, str], int], dict[str, str], dict[int, str], dict[int, str]]:
    """First pass over the whole model: map old figure/table labels to sequential numbers."""
    label_map: dict[tuple[str, str], int] = {}
    display_map: dict[str, str] = {}
    fig_captions: dict[int, str] = {}
    tab_captions: dict[int, str] = {}
    fig_n = 0
    tab_n = 0
    for idx, item in enumerate(items):
        t = item["t"]
        if t == "figure":
            fig_n += 1
            raw = item["caption"].strip()
            m = RE_FIG_CAPTION.match(raw)
            if not m:
                raise ValueError(f"Unparseable figure caption at item[{idx}]: {raw!r}")
            kind, ident, body = m.group(1), m.group(2), m.group(3)
            key = (kind, ident)
            if key in label_map:
                raise ValueError(f"Duplicate figure label '{kind} {ident}' at item[{idx}]")
            label_map[key] = fig_n
            display_map[f"{kind} {ident}"] = f"Hình {fig_n}"
            fig_captions[idx] = body
        elif t == "table":
            tab_n += 1
            raw = item["caption"].strip()
            m = RE_TAB_CAPTION.match(raw)
            if not m:
                raise ValueError(f"Unparseable table caption at item[{idx}]: {raw!r}")
            kind, ident, body = m.group(1), m.group(2), m.group(3)
            key = (kind, ident)
            if key in label_map:
                raise ValueError(f"Duplicate table label '{kind} {ident}' at item[{idx}]")
            label_map[key] = tab_n
            display_map[f"{kind} {ident}"] = f"Bảng {tab_n}"
            tab_captions[idx] = body
    return label_map, display_map, fig_captions, tab_captions


def rewrite_refs(
    text: str,
    label_map: dict[tuple[str, str], int],
    context: str = "",
) -> str:
    """Rewrite figure/table references using label_map; fail loudly on unknown references."""
    normalized = text.replace("&nbsp;", " ").replace("\u00a0", " ")

    def _replace(m: re.Match[str]) -> str:
        word = m.group(1)
        ident = m.group(2)
        kind = "Hình" if word.lower() == "hình" else "Bảng"
        key = (kind, ident)
        if key in label_map:
            return f"{word} {label_map[key]}"
        # Ignore non-numeric acronyms following ordinary words (e.g., "cấu hình VAD", "mô hình TTS").
        if not any(ch.isdigit() for ch in ident):
            return m.group(0)
        start = max(0, m.start() - 35)
        end = min(len(normalized), m.end() + 35)
        snippet = normalized[start:end]
        loc = f" in {context}" if context else ""
        raise ValueError(
            f"Unresolved figure/table reference {m.group(0)!r}{loc}: ...{snippet!r}..."
        )

    return RE_LABEL_REF.sub(_replace, normalized)


def format_inline(
    text: str,
    label_map: dict[tuple[str, str], int],
    break_slashes: bool = False,
    context: str = "",
) -> str:
    """Convert inline HTML markup, entities, quotes, and cross-references to LaTeX."""
    text = rewrite_refs(text, label_map, context=context)
    raw_parts = RE_TAG.split(text)
    tokens: list[tuple[str, str]] = []
    for part in raw_parts:
        if not part:
            continue
        if RE_TAG.fullmatch(part):
            tokens.append(("tag", part.lower()))
        else:
            decoded = html.unescape(part).replace("\u00a0", " ")
            tokens.append(("text", decoded))

    tokens = convert_straight_quotes(tokens)

    out: list[str] = []
    mono_depth = 0
    for kind, val in tokens:
        if kind == "tag":
            if val == "<b>":
                out.append(r"\textbf{")
            elif val == "</b>":
                out.append("}")
            elif val == "<i>":
                out.append(r"\textit{")
            elif val == "</i>":
                out.append("}")
            elif val.startswith("<font"):
                mono_depth += 1
                out.append(r"\texttt{")
            elif val == "</font>":
                mono_depth = max(0, mono_depth - 1)
                out.append("}")
        else:
            out.append(escape_latex(val, in_mono=(mono_depth > 0), break_slashes=break_slashes))
    return "".join(out)


def render_cover() -> str:
    """Render cover page following build_report.py (black, Times, centered, no page number)."""
    dots40 = "." * 40
    dots42 = "." * 42
    return rf"""\begin{{titlepage}}
\begin{{center}}
\setlength{{\parindent}}{{0pt}}
\setstretch{{1.15}}

{{\fontsize{{14pt}}{{19pt}}\selectfont\bfseries TRƯỜNG {dots40}\par}}
{{\fontsize{{14pt}}{{19pt}}\selectfont\bfseries KHOA {dots40}\par}}

\vspace{{0.7cm}}
{{\fontsize{{16pt}}{{22pt}}\selectfont\bfseries BÁO CÁO ĐỒ ÁN TỐT NGHIỆP\par}}

\vspace{{0.9cm}}
{{\fontsize{{34pt}}{{40pt}}\selectfont\bfseries SEN VIỆT\par}}

\vspace{{0.25cm}}
{{\fontsize{{15pt}}{{21pt}}\selectfont\bfseries
TRỢ LÝ GIỌNG NÓI HỎI ĐÁP VỀ VĂN HOÁ, LỊCH SỬ VÀ PHÁP LUẬT VIỆT NAM\\
SỬ DỤNG GEMINI LIVE VÀ RAG (RETRIEVAL-AUGMENTED GENERATION)\par}}

\vspace{{0.7cm}}
\includegraphics[width=5.3cm,keepaspectratio]{{../figs/cover_mascot.png}}

\vspace{{0.9cm}}
\begin{{tabular}}{{@{{}}p{{5.6cm}}p{{9.6cm}}@{{}}}}
\textbf{{Sinh viên thực hiện}} & : {dots42} \\[4pt]
\textbf{{Mã số sinh viên}} & : {dots42} \\[4pt]
\textbf{{Lớp}} & : {dots42} \\[4pt]
\textbf{{Giảng viên hướng dẫn}} & : {dots42} \\[4pt]
\textbf{{Niên khoá}} & : {dots42} \\
\end{{tabular}}

\vfill
{{\fontsize{{13pt}}{{19pt}}\selectfont\itshape ......, tháng 12 năm 2026\par}}
\end{{center}}
\end{{titlepage}}
"""


def compute_col_widths_pt(weights: list[float]) -> list[float]:
    k = len(weights)
    avail = TARGET_TABLE_WIDTH_PT - 2.0 * k * TABCOLSEP_PT - (k + 1) * ARRAYRULEWIDTH_PT
    total = sum(weights)
    return [avail * (w / total) for w in weights]


def render_table(
    item: dict,
    clean_caption: str,
    label_map: dict[tuple[str, str], int],
    idx: int,
) -> str:
    rows: list[list[str]] = item["rows"]
    weights: list[float] = item["widths"]
    center_cols = set(item.get("center", []))
    has_header = bool(item.get("header", True))
    col_pts = compute_col_widths_pt(weights)

    col_specs: list[str] = []
    for c_idx, w_pt in enumerate(col_pts):
        if c_idx in center_cols:
            col_specs.append(rf">{{\centering\arraybackslash}}p{{{w_pt:.2f}pt}}")
        else:
            col_specs.append(rf">{{\arraybackslash}}p{{{w_pt:.2f}pt}}")
    spec_str = "|" + "|".join(col_specs) + "|"

    cap_tex = format_inline(clean_caption, label_map, context=f"item[{idx}](table.caption)")
    lines: list[str] = []
    lines.append(r"{\tablefont\sloppy")
    lines.append(rf"\begin{{longtable}}{{{spec_str}}}")
    lines.append(rf"\caption{{{cap_tex}}} \\")

    if has_header and rows:
        hdr_cells = [
            r"\textbf{"
            + format_inline(cell, label_map, context=f"item[{idx}](table.header[{c_i}])")
            + "}"
            for c_i, cell in enumerate(rows[0])
        ]
        hdr_row = " & ".join(hdr_cells) + r" \\ \hline"
        lines.append(r"\hline")
        lines.append(hdr_row)
        lines.append(r"\endfirsthead")
        # Repeated header on continuation pages: NO top rule (matching reference PDF)
        lines.append(hdr_row)
        lines.append(r"\endhead")
        lines.append(r"\endfoot")
        lines.append(r"\endlastfoot")
        body_rows = rows[1:]
    else:
        lines.append(r"\hline")
        lines.append(r"\endfirsthead")
        lines.append(r"\endhead")
        lines.append(r"\endfoot")
        lines.append(r"\endlastfoot")
        body_rows = rows

    for r_i, row in enumerate(body_rows):
        cells = [
            format_inline(
                cell,
                label_map,
                break_slashes=True,
                context=f"item[{idx}](table.row[{r_i}][{c_i}])",
            )
            for c_i, cell in enumerate(row)
        ]
        lines.append(" & ".join(cells) + r" \\ \hline")

    lines.append(r"\end{longtable}")
    lines.append(r"}")
    return "\n".join(lines)


def render_figure(
    item: dict,
    clean_caption: str,
    label_map: dict[tuple[str, str], int],
    idx: int,
) -> str:
    rel_path = item["path"].replace("\\", "/")
    img_path = f"../{rel_path}"
    w_cm = min(float(item.get("w_cm", 15.0)), 16.0)
    h_cm = min(float(item.get("h_cm", 16.0)), 17.0)
    cap_tex = format_inline(clean_caption, label_map, context=f"item[{idx}](figure.caption)")
    return (
        "\\begin{reportfigure}\n"
        f"\\includegraphics[width={w_cm:.2f}cm,height={h_cm:.2f}cm,keepaspectratio]{{{img_path}}}\n"
        f"\\caption{{{cap_tex}}}\n"
        "\\end{reportfigure}"
    )


def _read_image_size_px(img_path: Path) -> tuple[int, int] | None:
    """Read PNG or JPEG pixel dimensions using Python stdlib only."""
    try:
        data = img_path.read_bytes()
    except OSError:
        return None
    if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        return (w, h) if w > 0 and h > 0 else None
    if len(data) >= 4 and data[:2] == b"\xff\xd8":
        i = 2
        n = len(data)
        while i + 9 < n:
            if data[i] != 0xFF:
                break
            marker = data[i + 1]
            i += 2
            if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                h, w = struct.unpack(">HH", data[i + 3 : i + 7])
                return (w, h) if w > 0 and h > 0 else None
            if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
                continue
            if i + 2 > n:
                break
            seg_len = struct.unpack(">H", data[i : i + 2])[0]
            if seg_len < 2:
                break
            i += seg_len
    return None


def _estimate_table_head_bp(item: dict) -> float:
    """Estimate vertical height (bp) of table caption + header row + first 2 body rows."""
    rows: list[list[str]] = item.get("rows", [])
    weights: list[float] = item.get("widths", [])
    has_header = bool(item.get("header", True))
    col_pts = compute_col_widths_pt(weights) if weights else []
    n_rows = min(len(rows), 3 if has_header else 2)
    rows_bp = 0.0
    for r in rows[:n_rows]:
        max_lines = 1
        for c_idx, cell in enumerate(r):
            plain = html.unescape(re.sub(r"<[^>]+>", "", cell)).strip()
            col_w = col_pts[c_idx] if c_idx < len(col_pts) else 100.0
            chars_per_line = max(6.0, col_w / 5.4)
            lines = max(1, math.ceil(len(plain) / chars_per_line))
            max_lines = max(max_lines, lines)
        rows_bp += max_lines * 16.1
    # Caption baseline + gap to top rule + \LTpre overhead (~35 bp)
    return 35.0 + rows_bp


def _estimate_figure_bp(item: dict) -> float:
    """Estimate vertical height (bp) of rendered figure + caption."""
    w_cm = min(float(item.get("w_cm", 15.0)), 16.0)
    h_cm = min(float(item.get("h_cm", 16.0)), 17.0)
    rel_path = item["path"].replace("\\", "/")
    img_file = HERE.parent / rel_path
    px = _read_image_size_px(img_file)
    if px:
        im_w, im_h = px
        scale = min(w_cm / im_w, h_cm / im_h)
        rendered_h_cm = im_h * scale
    else:
        rendered_h_cm = h_cm
    rendered_h_bp = rendered_h_cm * 72.0 / 2.54
    # intextsep (15.6) + img->caption (29.4) + caption (~19.4)
    return rendered_h_bp + 64.4


def estimate_heading_needspace_bp(items: list[dict], idx: int) -> float | None:
    """Compute required vertical space (bp) so heading at idx is never orphaned.

    Returns None when the heading immediately follows its parent heading (the parent
    already reserves combined space and we must keep their glue/nobreak intact).
    """
    t = items[idx]["t"]
    prev_t = items[idx - 1]["t"] if idx > 0 else None
    if (t == "h2" and prev_t == "h1") or (t == "h3" and prev_t == "h2"):
        return None

    # Accumulate heading height across chained headings (e.g., h1 -> h2, h2 -> h3).
    heading_bp = 0.0
    j = idx
    first = True
    while j < len(items) and items[j]["t"] in ("front", "h1", "h2", "h3"):
        cur_t = items[j]["t"]
        if first:
            if cur_t in ("front", "h1"):
                heading_bp += 36.0
            elif cur_t == "h2":
                heading_bp += 48.0  # before-sep (19) + line (20) + after-sep (9)
            else:  # h3
                heading_bp += 46.0  # before-sep (19) + line (18) + after-sep (9)
            first = False
        else:
            if cur_t == "h2":
                heading_bp += 40.0  # H1 -> H2 baseline gap
            elif cur_t == "h3":
                heading_bp += 33.0  # H2 -> H3 baseline gap
            else:
                break
        j += 1

    nxt = items[j] if j < len(items) else None
    if nxt is None or nxt["t"] in ("front", "h1"):
        return max(90.0, heading_bp)

    nt = nxt["t"]
    if nt == "table":
        # Heading + table caption + header row + first 2 rows (min 130 bp, cap 260 bp)
        return min(max(heading_bp + _estimate_table_head_bp(nxt), 130.0), 260.0)
    if nt == "figure":
        # Heading + entire figure + caption (cap below usable text height ~728 bp)
        return min(heading_bp + _estimate_figure_bp(nxt), 680.0)
    if nt == "p" and j + 1 < len(items) and items[j + 1]["t"] == "figure":
        # Heading + the paragraph that introduces the figure + the whole figure: keep them on
        # one page so a description is never separated from the diagram it describes.
        plain = html.unescape(re.sub(r"<[^>]+>", "", nxt.get("text", "")))
        para_bp = math.ceil(len(plain) / 80.0) * 19.5 + 8.0
        return min(heading_bp + para_bp + _estimate_figure_bp(items[j + 1]), 700.0)
    # Paragraph / list / ref: heading + at least 3 lines (~58.5 bp body; total ~106 bp)
    return max(heading_bp + 58.5, 90.0)


def build_tex(model_path: Path, out_path: Path) -> None:
    items: list[dict] = json.loads(model_path.read_text(encoding="utf-8"))
    # Pass 1: build complete label_map across the entire model (including appendix tables)
    # before emitting any text so both forward and backward references resolve accurately.
    label_map, display_map, fig_captions, tab_captions = build_label_map(items)

    chunks: list[str] = []
    chunks.append(r"\input{preamble.tex}")
    chunks.append(r"\begin{document}")
    chunks.append(r"\pagenumbering{Alph}")
    chunks.append(render_cover())
    chunks.append(r"\pagenumbering{roman}")
    chunks.append(r"\setcounter{page}{1}")

    entered_main = False

    for idx, item in enumerate(items):
        t = item["t"]

        if t == "front":
            title = item["text"].strip()
            guard_bp = estimate_heading_needspace_bp(items, idx)
            guard = rf"\headingneedspace{{{guard_bp:.0f}bp}}" if guard_bp is not None else ""
            if title == "LỜI CẢM ƠN":
                if guard:
                    chunks.append(guard)
                chunks.append(r"\phantomsection\addcontentsline{toc}{section}{LỜI CẢM ƠN}")
                chunks.append(r"\section*{LỜI CẢM ƠN}")
            elif title == "TÓM TẮT":
                chunks.append(r"\clearpage")
                if guard:
                    chunks.append(guard)
                chunks.append(r"\phantomsection\addcontentsline{toc}{section}{TÓM TẮT}")
                chunks.append(r"\section*{TÓM TẮT}")
            elif title == "ABSTRACT":
                if guard:
                    chunks.append(guard)
                chunks.append(r"\vspace{0.3cm}")
                chunks.append(r"\phantomsection\addcontentsline{toc}{section}{ABSTRACT}")
                chunks.append(r"\section*{ABSTRACT}")
            elif title == "MỤC LỤC":
                chunks.append(r"\clearpage")
                chunks.append(r"\tableofcontents")
            elif title == "DANH MỤC HÌNH":
                chunks.append(r"\clearpage")
                chunks.append(r"\phantomsection\addcontentsline{toc}{section}{DANH MỤC HÌNH}")
                chunks.append(r"\listoffigures")
            elif title == "DANH MỤC BẢNG":
                chunks.append(r"\clearpage")
                chunks.append(r"\phantomsection\addcontentsline{toc}{section}{DANH MỤC BẢNG}")
                chunks.append(r"\listoftables")
            else:
                chunks.append(r"\clearpage")
                if guard:
                    chunks.append(guard)
                esc = format_inline(title, label_map, context=f"item[{idx}](front)")
                chunks.append(rf"\phantomsection\addcontentsline{{toc}}{{section}}{{{esc}}}")
                chunks.append(rf"\section*{{{esc}}}")

        elif t == "h1":
            chunks.append(r"\clearpage")
            if not entered_main:
                entered_main = True
                chunks.append(r"\pagenumbering{arabic}")
                chunks.append(r"\setcounter{page}{1}")
            guard_bp = estimate_heading_needspace_bp(items, idx)
            if guard_bp is not None:
                chunks.append(rf"\headingneedspace{{{guard_bp:.0f}bp}}")
            raw = item["text"].strip()
            if RE_H1_PREFIX.match(raw):
                clean = RE_H1_PREFIX.sub("", raw).upper()
                esc = format_inline(clean, label_map, context=f"item[{idx}](h1)")
                chunks.append(rf"\section{{{esc}}}")
            else:
                esc = format_inline(raw.upper(), label_map, context=f"item[{idx}](h1)")
                chunks.append(rf"\phantomsection\section*{{{esc}}}")
                chunks.append(rf"\addcontentsline{{toc}}{{section}}{{{esc}}}")

        elif t == "h2":
            guard_bp = estimate_heading_needspace_bp(items, idx)
            if guard_bp is not None:
                chunks.append(rf"\headingneedspace{{{guard_bp:.0f}bp}}")
            raw = item["text"].strip()
            if RE_H2_NUM_PREFIX.match(raw):
                clean = RE_H2_NUM_PREFIX.sub("", raw)
                esc = format_inline(clean, label_map, context=f"item[{idx}](h2)")
                chunks.append(rf"\subsection{{{esc}}}")
            else:
                m_let = RE_H2_LETTER_PREFIX.match(raw)
                if m_let:
                    letter = escape_latex(m_let.group(1))
                    rest = format_inline(m_let.group(2), label_map, context=f"item[{idx}](h2)")
                    toc_txt = format_inline(raw, label_map, context=f"item[{idx}](h2)")
                    chunks.append(rf"\phantomsection\subsection*{{{letter}\hspace{{1em}}{rest}}}")
                    chunks.append(rf"\addcontentsline{{toc}}{{subsection}}{{{toc_txt}}}")
                else:
                    esc = format_inline(raw, label_map, context=f"item[{idx}](h2)")
                    chunks.append(rf"\phantomsection\subsection*{{{esc}}}")
                    chunks.append(rf"\addcontentsline{{toc}}{{subsection}}{{{esc}}}")

        elif t == "h3":
            guard_bp = estimate_heading_needspace_bp(items, idx)
            if guard_bp is not None:
                chunks.append(rf"\headingneedspace{{{guard_bp:.0f}bp}}")
            esc = format_inline(RE_H3_NUM_PREFIX.sub("", item["text"].strip()), label_map, context=f"item[{idx}](h3)")
            chunks.append(rf"\subsubsection{{{esc}}}")

        elif t == "p":
            style = item.get("style", "body")
            body = format_inline(item["text"].strip(), label_map, context=f"item[{idx}](p:{style})")
            if style == "note":
                chunks.append(f"\\begin{{notepara}}\n{body}\n\\end{{notepara}}")
            else:
                chunks.append(body + "\n")

        elif t == "sign":
            body = format_inline(item["text"].strip(), label_map, context=f"item[{idx}](sign)")
            chunks.append(
                "\\vspace{0.6cm}\n"
                "\\begin{flushright}\n"
                f"\\textit{{{body}}}\n"
                "\\end{flushright}"
            )

        elif t == "bullets":
            lines = [r"\begin{itemize}"]
            for b_i, it in enumerate(item["items"]):
                lines.append(
                    r"\item "
                    + format_inline(it.strip(), label_map, context=f"item[{idx}](bullets[{b_i}])")
                )
            lines.append(r"\end{itemize}")
            chunks.append("\n".join(lines))

        elif t == "numbered":
            lines = [r"\begin{enumerate}"]
            for n_i, it in enumerate(item["items"]):
                lines.append(
                    r"\item "
                    + format_inline(it.strip(), label_map, context=f"item[{idx}](numbered[{n_i}])")
                )
            lines.append(r"\end{enumerate}")
            chunks.append("\n".join(lines))

        elif t == "table":
            chunks.append(render_table(item, tab_captions[idx], label_map, idx))

        elif t == "figure":
            chunks.append(render_figure(item, fig_captions[idx], label_map, idx))

        elif t == "ref":
            n = item["n"]
            body = format_inline(
                item["text"].strip(),
                label_map,
                break_slashes=True,
                context=f"item[{idx}](ref[{n}])",
            )
            chunks.append(rf"\refitem{{{n}}}{{{body}}}")

        else:
            raise ValueError(f"Unknown model element type: {t!r} at index {idx}")

    chunks.append(r"\end{document}")
    out_path.write_text("\n\n".join(chunks) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({len(items)} items; {len(fig_captions)} figures, {len(tab_captions)} tables)")
    print("Renumbering map:", json.dumps(display_map, ensure_ascii=False))


def main() -> None:
    model_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MODEL
    out_path = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT
    build_tex(model_path, out_path)


if __name__ == "__main__":
    main()
