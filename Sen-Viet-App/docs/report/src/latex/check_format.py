"""Verify formatting of the XeLaTeX-generated report PDF against SPEC.md targets.

Usage:
    python check_format.py [pdf_path] [--ref]
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
DEFAULT_PDF = HERE.parent.parent / "bao-cao-sen-viet-mau-truong.pdf"
REF_PDF = HERE.parent.parent / "reference" / "mau-tham-khao.pdf"
LOG_PATH = HERE / "report.log"
TEX_PATH = HERE / "report.tex"

TOL_DIST = 0.6
TOL_SIZE = 0.2


def med(vals: list[float]) -> float | None:
    return statistics.median(vals) if vals else None


def extract_page_lines(page: fitz.Page) -> list[dict]:
    """Extract visual lines sorted top-to-bottom, merging spans on the same baseline."""
    d = page.get_text("dict")
    raw_spans = []
    for b in d["blocks"]:
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            for s in l["spans"]:
                if s["text"].strip():
                    raw_spans.append(s)
    # Group spans within 1.5 bp of the same y baseline
    raw_spans.sort(key=lambda s: (round(s["origin"][1], 1), s["origin"][0]))
    lines: list[dict] = []
    for s in raw_spans:
        y = s["origin"][1]
        if lines and abs(y - lines[-1]["y"]) <= 1.5:
            lines[-1]["spans"].append(s)
        else:
            lines.append({"y": y, "spans": [s]})

    for ln in lines:
        ln["spans"].sort(key=lambda s: s["origin"][0])
        ln["x0"] = ln["spans"][0]["origin"][0]
        ln["x1"] = max(s["bbox"][2] for s in ln["spans"])
        ln["text"] = " ".join(s["text"].strip() for s in ln["spans"])
        ln["raw_text"] = "".join(s["text"] for s in ln["spans"]).strip()
        # Dominant span (longest non-space text)
        dom = max(ln["spans"], key=lambda s: len(s["text"].strip()))
        ln["size"] = dom["size"]
        ln["font"] = dom["font"]
        ln["y"] = statistics.median(s["origin"][1] for s in ln["spans"])
    return lines


def extract_table_geometry(page: fitz.Page) -> dict:
    """Extract horizontal rules, vertical rules, and table bounding boxes on a page."""
    draws = page.get_drawings()
    hlines = []
    vlines = []
    for r in draws:
        x0, y0, x1, y1 = r["rect"]
        w = x1 - x0
        h = y1 - y0
        if h < 1.5 and w > 50:
            hlines.append((round(y0, 2), round(x0, 2), round(x1, 2), round(w, 2)))
        elif w < 1.5 and h > 5:
            vlines.append((round(x0, 2), round(y0, 2), round(y1, 2), round(h, 2)))
    return {"hlines": sorted(hlines), "vlines": sorted(vlines)}


def classify_line(ln: dict, page_h: float, table_y_ranges: list[tuple[float, float]]) -> str:
    y = ln["y"]
    sz = ln["size"]
    font = ln["font"]
    txt = ln["raw_text"]
    if y > page_h - 45:
        return "pagenum"
    for y0, y1 in table_y_ranges:
        if y0 - 1.0 <= y <= y1 + 1.0:
            return "table_cell"
    if re.match(r"^Hình\s+\d+\s*:", txt):
        return "fig_cap"
    if re.match(r"^Bảng\s+\d+\s*:", txt):
        return "tab_cap"
    if "BoldItalic" in font:
        if abs(sz - 17.93) < 0.6:
            return "h1"
        if abs(sz - 15.94) < 0.6:
            return "h2"
        if abs(sz - 13.95) < 0.6:
            return "h3"
    if abs(sz - 12.95) < 0.5:
        return "body"
    if abs(sz - 10.79) < 0.5:
        return "note_or_small"
    return "other"


def find_table_y_ranges(hlines: list[tuple[float, float, float, float]], vlines: list[tuple[float, float, float, float]]) -> list[tuple[float, float]]:
    """Cluster horizontal/vertical rules into distinct table vertical spans."""
    if not hlines and not vlines:
        return []
    ys = []
    for y, _, _, _ in hlines:
        ys.append((y, y))
    for _, y0, y1, _ in vlines:
        ys.append((y0, y1))
    ys.sort()
    merged: list[list[float]] = []
    for y0, y1 in ys:
        if not merged or y0 > merged[-1][1] + 22.0:
            merged.append([y0, y1])
        else:
            merged[-1][1] = max(merged[-1][1], y1)
    return [(a, b) for a, b in merged]


def check_pdf(pdf_path: Path, is_ref: bool = False) -> int:
    doc = fitz.open(pdf_path)
    n_pages = len(doc)

    # Determine where main body (Arabic numbering) starts
    main_start = 0
    roman_pages = []
    arabic_pages = []
    cover_has_pagenum = False

    if not is_ref:
        for pno in range(n_pages):
            lines = extract_page_lines(doc[pno])
            pnums = [ln for ln in lines if ln["y"] > doc[pno].rect.height - 45]
            if pno == 0:
                cover_has_pagenum = len(pnums) > 0
                continue
            if pnums:
                t = pnums[-1]["raw_text"].strip()
                if re.fullmatch(r"[ivxlcdm]+", t):
                    roman_pages.append((pno + 1, t))
                elif re.fullmatch(r"\d+", t):
                    arabic_pages.append((pno + 1, int(t)))
                    if main_start == 0:
                        main_start = pno
    else:
        main_start = 0
        for pno in range(n_pages):
            lines = extract_page_lines(doc[pno])
            pnums = [ln for ln in lines if ln["y"] > doc[pno].rect.height - 45]
            if pnums and re.fullmatch(r"\d+", pnums[-1]["raw_text"].strip()):
                arabic_pages.append((pno + 1, int(pnums[-1]["raw_text"].strip())))

    # Metrics accumulators
    page_ws, page_hs = [], []
    left_xs, right_xs, indents = [], [], []
    body_sizes, h1_sizes, h2_sizes, h3_sizes = [], [], [], []
    fig_cap_sizes, tab_cap_sizes, tab_cell_sizes, note_sizes = [], [], [], []
    body_leadings, h1_leadings, tab_leadings = [], [], []
    first_body_ys, first_h1_ys = [], []
    max_text_y = 0.0
    pagenum_ys, pagenum_xs, pagenum_sizes = [], [], []

    gaps_body_h2, gaps_h2_h3, gaps_h3_body, gaps_h2_body = [], [], [], []
    gaps_h1_h2, gaps_tab_h2, gaps_fig_h3, gaps_fig_h2 = [], [], [], []
    gaps_img_cap, gaps_cap_body = [], []
    gaps_body_tabcap, gaps_tabcap_toprule = [], []
    tab_widths, tab_first_dy, tab_hpad = [], [], []
    repeated_header_has_toprule = []

    img_max_w = 0.0
    img_max_h = 0.0
    fig_nums: list[int] = []
    tab_nums: list[int] = []
    fig_caps_by_num: dict[int, str] = {}
    tab_caps_by_num: dict[int, str] = {}
    in_text_refs: list[dict] = []
    body_blocks: list[dict] = []
    old_refs: list[str] = []
    non_black_spans = 0
    notdef_hits = 0
    embedded_fonts: set[str] = set()

    # No leading word boundary: PDF extraction can glue words like "ởBảng 4.1".
    old_ref_re = re.compile(r"(?:Hình|Bảng|hình|bảng)\s*(?:[A-Z]\.\d+|[A-Z]?\d+\.\d+)")
    in_text_ref_re = re.compile(r"(Hình|Bảng|hình|bảng)\s*(\d+)(?!\.\d)(?!\d)")
    cap_fig_re = re.compile(r"^Hình\s+(\d+)\s*:\s*(.*)$")
    cap_tab_re = re.compile(r"^Bảng\s+(\d+)\s*:\s*(.*)$")

    # Per-page extracted data for cross-page widow/club, heading-indent, orphan-heading, and fill checks
    page_records: list[dict] = []

    for pno in range(n_pages):
        page = doc[pno]
        rect = page.rect
        page_ws.append(rect.width)
        page_hs.append(rect.height)

        for f in page.get_fonts():
            embedded_fonts.add(f[3])

        d = page.get_text("dict")
        for b in d["blocks"]:
            if b["type"] == 0:
                for l in b["lines"]:
                    for s in l["spans"]:
                        txt = s["text"]
                        if txt.strip():
                            if s.get("color", 0) != 0:
                                non_black_spans += 1
                            if "\ufffd" in txt:
                                notdef_hits += 1

        # Scan full page text (no leading word boundary) to catch glued words like "ởBảng 4.1"
        # and cross-line/cross-span hits.
        full_page_txt = page.get_text("text")
        for m in old_ref_re.finditer(full_page_txt):
            hit = " ".join(m.group(0).split())
            old_refs.append(f"P{pno+1}: {hit}")

        lines = extract_page_lines(page)
        tgeom = extract_table_geometry(page)
        tranges = find_table_y_ranges(tgeom["hlines"], tgeom["vlines"])
        imgs = [b["bbox"] for b in d["blocks"] if b["type"] == 1]
        for ln in lines:
            ln["cls"] = classify_line(ln, rect.height, tranges)
        pnum_lines = [ln for ln in lines if ln["cls"] == "pagenum"]
        pnum_label = pnum_lines[-1]["raw_text"].strip() if pnum_lines else "-"
        content_lines = [ln for ln in lines if ln["cls"] != "pagenum"]

        # Detect TOC / LOF / LOT pages (front-matter generated lists)
        is_toc_like = (
            any(
                ln["cls"] == "h1" and ln["raw_text"].strip() in ("MỤC LỤC", "DANH MỤC HÌNH", "DANH MỤC BẢNG")
                for ln in content_lines
            )
            or (len(content_lines) >= 2 and all("..." in ln["raw_text"] for ln in content_lines[: min(3, len(content_lines))]))
        )
        y_top = 56.69
        y_bot = rect.height - 56.69
        y_max_page = max(
            [ln["y"] for ln in content_lines]
            + [im[3] for im in imgs]
            + [r[1] for r in tranges]
            + [y_top]
        )
        fill_pct = 100.0 * (y_max_page - y_top) / max(1.0, y_bot - y_top)
        page_records.append(
            {
                "pno": pno,
                "label": pnum_label,
                "height": rect.height,
                "content_lines": content_lines,
                "imgs": imgs,
                "tranges": tranges,
                "is_cover": (not is_ref and pno == 0),
                "is_toc_like": is_toc_like,
                "fill_pct": fill_pct,
                "starts_h1": bool(content_lines and content_lines[0]["cls"] == "h1"),
            }
        )

        # Skip cover page for body layout measurements (and front matter for strict body metrics)
        if not is_ref and pno < main_start:
            # Still collect page number baseline on roman pages
            if pno >= 1:
                for ln in pnum_lines:
                    pagenum_ys.append(ln["y"])
                    pagenum_xs.append(0.5 * (ln["x0"] + ln["x1"]))
                    pagenum_sizes.append(ln["size"])
            continue

        # Collect captions and in-text figure/table references on body pages (excluding TOC/LOF/LOT)
        if not is_toc_like:
            for b in page.get_text("blocks"):
                if b[6] != 0 or b[1] > rect.height - 45:
                    continue
                b_txt = " ".join(b[4].split())
                if not b_txt:
                    continue
                mf = cap_fig_re.match(b_txt)
                if mf:
                    fig_caps_by_num[int(mf.group(1))] = mf.group(2).strip()
                    continue
                mt = cap_tab_re.match(b_txt)
                if mt:
                    tab_caps_by_num[int(mt.group(1))] = mt.group(2).strip()
                    continue
                body_blocks.append({"pdf_page": pno + 1, "label": pnum_label, "text": b_txt})
                for rm in in_text_ref_re.finditer(b_txt):
                    kind = "Hình" if rm.group(1).lower() == "hình" else "Bảng"
                    num = int(rm.group(2))
                    in_text_refs.append(
                        {
                            "pdf_page": pno + 1,
                            "label": pnum_label,
                            "kind": kind,
                            "num": num,
                            "raw": rm.group(0),
                            "block": b_txt,
                        }
                    )

        # Images on page (main body)
        for bx0, by0, bx1, by1 in imgs:
            img_max_w = max(img_max_w, bx1 - bx0)
            img_max_h = max(img_max_h, by1 - by0)

        # Page number metrics
        for ln in lines:
            if ln["cls"] == "pagenum":
                pagenum_ys.append(ln["y"])
                pagenum_xs.append(0.5 * (ln["x0"] + ln["x1"]))
                pagenum_sizes.append(ln["size"])
            else:
                max_text_y = max(max_text_y, ln["y"])

        # First line on page
        if content_lines and not imgs:
            f0 = content_lines[0]
            if f0["cls"] == "body" and f0["y"] < 80:
                first_body_ys.append(f0["y"])
            elif f0["cls"] == "h1" and f0["y"] < 90:
                first_h1_ys.append(f0["y"])

        # Collect font sizes & margins
        for ln in content_lines:
            c = ln["cls"]
            if c == "body":
                body_sizes.append(ln["size"])
                if abs(ln["x0"] - 85.04) < 3.0:
                    left_xs.append(ln["x0"])
                elif abs(ln["x0"] - 113.39) < 3.0:
                    indents.append(ln["x0"] - 85.04)
                if ln["x1"] > 525:
                    right_xs.append(ln["x1"])
            elif c == "h1":
                h1_sizes.append(ln["size"])
            elif c == "h2":
                h2_sizes.append(ln["size"])
            elif c == "h3":
                h3_sizes.append(ln["size"])
            elif c == "fig_cap":
                fig_cap_sizes.append(ln["size"])
                m = re.match(r"^Hình\s+(\d+)\s*:", ln["raw_text"])
                if m:
                    fig_nums.append(int(m.group(1)))
            elif c == "tab_cap":
                tab_cap_sizes.append(ln["size"])
                m = re.match(r"^Bảng\s+(\d+)\s*:", ln["raw_text"])
                if m:
                    tab_nums.append(int(m.group(1)))
            elif c == "table_cell":
                if abs(ln["size"] - 10.79) < 0.5:
                    tab_cell_sizes.append(ln["size"])
            elif c == "note_or_small":
                note_sizes.append(ln["size"])

        # Pairwise consecutive line gaps
        for i in range(len(content_lines) - 1):
            a, b = content_lines[i], content_lines[i + 1]
            dy = b["y"] - a["y"]
            ca, cb = a["cls"], b["cls"]
            if ca == "body" and cb == "body" and 14 < dy < 25:
                body_leadings.append(dy)
            elif ca == "h1" and cb == "h1" and 20 < dy < 35:
                h1_leadings.append(dy)
            elif ca == "body" and cb == "h2" and 25 < dy < 65:
                gaps_body_h2.append(dy)
            elif ca == "h2" and cb == "h3" and 20 < dy < 50:
                gaps_h2_h3.append(dy)
            elif ca == "h3" and cb == "body" and 18 < dy < 45:
                gaps_h3_body.append(dy)
            elif ca == "h2" and cb == "body" and 18 < dy < 45:
                gaps_h2_body.append(dy)
            elif ca == "h1" and cb == "h2" and 25 < dy < 60:
                gaps_h1_h2.append(dy)
            elif ca == "fig_cap" and cb == "body" and 20 < dy < 55:
                # Ensure no image sits between a and b
                if not any(a["y"] < im[1] < b["y"] for im in imgs):
                    gaps_cap_body.append(dy)
            elif ca == "fig_cap" and cb == "h3" and 25 < dy < 65:
                gaps_fig_h3.append(dy)
            elif ca == "fig_cap" and cb == "h2" and 25 < dy < 65:
                gaps_fig_h2.append(dy)
            elif ca == "body" and cb == "tab_cap" and 15 < dy < 45:
                gaps_body_tabcap.append(dy)

        # Image bottom -> figure caption baseline
        for im in imgs:
            im_bot = im[3]
            caps_below = [ln for ln in content_lines if ln["cls"] == "fig_cap" and ln["y"] > im_bot]
            if caps_below:
                dy = caps_below[0]["y"] - im_bot
                if 15 < dy < 50:
                    gaps_img_cap.append(dy)

        # Table geometry checks per table range on page
        for ty0, ty1 in tranges:
            # Horizontal rules inside this table
            th = [h for h in tgeom["hlines"] if ty0 - 1.5 <= h[0] <= ty1 + 1.5]
            tv = [v for v in tgeom["vlines"] if v[1] >= ty0 - 2.0 and v[2] <= ty1 + 2.0]
            if th:
                xs_min = min(h[1] for h in th)
                xs_max = max(h[2] for h in th)
                w = xs_max - xs_min
                if w > 300:
                    tab_widths.append(w)

                # Check if table starts with a caption above it, OR is a continuation at top of page
                caps_above = [ln for ln in content_lines if ln["cls"] == "tab_cap" and ty0 - 40 < ln["y"] < ty0]
                if caps_above:
                    cap_y = caps_above[-1]["y"]
                    top_rule_y = th[0][0]
                    gaps_tabcap_toprule.append(top_rule_y - cap_y)
                elif ty0 < 90:
                    # Continuation table at top of page!
                    # Check if there is a horizontal rule ABOVE the first row of text
                    cells = [ln for ln in content_lines if ln["cls"] == "table_cell" and ty0 - 2 <= ln["y"] <= ty1 + 2]
                    if cells:
                        first_cell_y = cells[0]["y"]
                        has_top = any(h[0] < first_cell_y - 2.0 for h in th)
                        repeated_header_has_toprule.append(has_top)

                # First baseline below a horizontal rule & intra-cell line spacing
                cells = [ln for ln in content_lines if ln["cls"] == "table_cell" and ty0 - 2 <= ln["y"] <= ty1 + 2]
                rule_ys = sorted(set(h[0] for h in th))
                for c in cells:
                    if abs(c["size"] - 10.79) > 0.4:
                        continue
                    above = [ry for ry in rule_ys if ry < c["y"]]
                    if above:
                        d_rule = c["y"] - above[-1]
                        if 8.0 < d_rule < 15.0:
                            tab_first_dy.append(d_rule)
                # Intra-cell wrapped line spacing (two consecutive lines with NO rule between them)
                for i in range(len(cells) - 1):
                    c1, c2 = cells[i], cells[i + 1]
                    if abs(c1["size"] - 10.79) > 0.4 or abs(c2["size"] - 10.79) > 0.4:
                        continue
                    if not any(c1["y"] < ry < c2["y"] for ry in rule_ys):
                        dy = c2["y"] - c1["y"]
                        if 12.0 < dy < 20.0:
                            tab_leadings.append(dy)

                # Horizontal cell padding (left-aligned cell text x0 minus nearest vline to its left)
                v_xs = sorted(set(v[0] for v in tv))
                if v_xs:
                    for c in cells:
                        for sp in c["spans"]:
                            sx = sp["origin"][0]
                            left_vs = [vx for vx in v_xs if vx < sx]
                            if left_vs:
                                pad = sx - left_vs[-1]
                                if 1.5 < pad < 6.0:
                                    tab_hpad.append(pad)

                # Table bottom rule -> H2 below on same page
                bot_rule_y = th[-1][0]
                below_lines = [ln for ln in content_lines if ln["y"] > bot_rule_y + 5]
                if below_lines and below_lines[0]["cls"] == "h2":
                    dy = below_lines[0]["y"] - bot_rule_y
                    if 25 < dy < 70:
                        gaps_tab_h2.append(dy)

    # --- Additional layout quality checks (indent-first, orphan headings, widows/clubs, under-filled pages) ---
    def _is_list_start(ln: dict) -> bool:
        txt = ln["raw_text"]
        return (txt.startswith("•") or bool(re.match(r"^\d+\.\s*", txt))) and (90.0 <= ln["x0"] <= 108.0)

    def _is_ref_start(ln: dict) -> bool:
        return bool(re.match(r"^\[\d+\]", ln["raw_text"])) and abs(ln["x0"] - 85.04) < 3.0

    def _is_para_indent(ln: dict) -> bool:
        return abs(ln["x0"] - (85.04 + 28.35)) <= 2.0

    def _is_normal_cont(ln: dict) -> bool:
        return abs(ln["x0"] - 85.04) <= 2.0 and not _is_ref_start(ln)

    def _in_list_block(cl: list[dict], idx: int) -> bool:
        """True if body line at idx belongs to a bullet/numbered list item (start or continuation)."""
        if _is_list_start(cl[idx]):
            return True
        if not _is_para_indent(cl[idx]):
            return False
        k = idx - 1
        while k >= 0 and cl[k]["cls"] == "body" and (cl[k + 1]["y"] - cl[k]["y"]) < 24.0:
            if _is_list_start(cl[k]):
                return True
            if not _is_para_indent(cl[k]):
                return False
            k -= 1
        return False

    def _continues_across(prev_cl: list[dict], next_cl: list[dict]) -> bool:
        if not prev_cl or not next_cl:
            return False
        prev_ln = prev_cl[-1]
        next_ln = next_cl[0]
        if prev_ln["cls"] != "body" or next_ln["cls"] != "body":
            return False
        if prev_ln["x1"] < 510.0:
            return False
        if _is_normal_cont(next_ln):
            return True
        if _in_list_block(prev_cl, len(prev_cl) - 1) and _is_para_indent(next_ln) and not _is_list_start(next_ln):
            return True
        return False

    first_para_total = 0
    first_para_bad: list[str] = []
    orphan_headings: list[str] = []
    widow_club_hits: list[str] = []
    underfilled_pages: list[dict] = []

    for rec in page_records:
        if rec["is_cover"] or rec["is_toc_like"]:
            continue
        cl = rec["content_lines"]
        imgs = rec["imgs"]
        p_tag = f"P{rec['pno']+1}({rec['label']})"
        y_bot = rec["height"] - 56.69

        # 1. First body paragraph after each heading must be indented to 85.04 + 28.35 within 0.6 bp
        for i, ln in enumerate(cl):
            if ln["cls"] in ("h1", "h2", "h3"):
                # Skip to the last wrapped line of this heading
                if i + 1 < len(cl) and cl[i + 1]["cls"] == ln["cls"]:
                    continue
                if i + 1 < len(cl) and cl[i + 1]["cls"] == "body":
                    nxt = cl[i + 1]
                    if _is_list_start(nxt) or _is_ref_start(nxt) or nxt["x0"] > 200.0:
                        continue
                    first_para_total += 1
                    if abs(nxt["x0"] - (85.04 + 28.35)) > TOL_DIST:
                        first_para_bad.append(f"{p_tag}:{nxt['x0']:.2f}")

                # 2. No heading within the last 80bp of text area (or anywhere) without following content on page
                has_content_below = any(
                    x["cls"] not in ("h1", "h2", "h3", "pagenum") for x in cl[i + 1 :]
                ) or any(im[1] > ln["y"] for im in imgs)
                if not has_content_below and (ln["y"] >= y_bot - 80.0 or True):
                    orphan_headings.append(f"{p_tag}:{ln['raw_text'][:25]}@y={ln['y']:.1f}")

    # 3. Widows (lone top body line) and clubs (lone bottom body line)
    for idx, rec in enumerate(page_records):
        if rec["is_cover"] or rec["is_toc_like"]:
            continue
        cl = rec["content_lines"]
        imgs = rec["imgs"]
        if not cl:
            continue
        p_tag = f"P{rec['pno']+1}({rec['label']})"

        # Check widow at top of page
        if idx > 0 and not page_records[idx - 1]["is_cover"] and not page_records[idx - 1]["is_toc_like"]:
            prev_rec = page_records[idx - 1]
            if not rec["starts_h1"] and not any(im[3] < cl[0]["y"] for im in imgs):
                if _continues_across(prev_rec["content_lines"], cl):
                    f0 = cl[0]
                    is_lone = False
                    if len(cl) == 1:
                        is_lone = True
                    else:
                        f1 = cl[1]
                        if f1["cls"] != "body" or (f1["y"] - f0["y"]) > 24.0 or any(f0["y"] < im[1] < f1["y"] for im in imgs):
                            is_lone = True
                        elif _is_normal_cont(f0) and (_is_para_indent(f1) or _is_list_start(f1)):
                            is_lone = True
                        elif _is_para_indent(f0) and (_is_list_start(f1) or not _is_para_indent(f1)):
                            is_lone = True
                    if is_lone:
                        widow_club_hits.append(f"widow@{p_tag}:{f0['raw_text'][:24]!r}")

        # Check club at bottom of page
        if idx + 1 < len(page_records) and not page_records[idx + 1]["is_toc_like"]:
            next_rec = page_records[idx + 1]
            if not next_rec["starts_h1"] and not any(im[1] > cl[-1]["y"] for im in imgs):
                if _continues_across(cl, next_rec["content_lines"]):
                    l0 = cl[-1]
                    is_lone = False
                    if len(cl) == 1:
                        is_lone = True
                    else:
                        lp = cl[-2]
                        if lp["cls"] != "body" or (l0["y"] - lp["y"]) > 24.0 or any(lp["y"] < im[1] < l0["y"] for im in imgs):
                            is_lone = True
                        elif _is_list_start(l0):
                            is_lone = True
                        elif _is_para_indent(l0) and not _in_list_block(cl, len(cl) - 1):
                            is_lone = True
                    if is_lone:
                        widow_club_hits.append(f"club@{p_tag}:{l0['raw_text'][:24]!r}")

    # 4. Audit under-filled pages (< 55% of text area, excluding cover and last page of a chapter/front section)
    for idx, rec in enumerate(page_records):
        if rec["is_cover"]:
            continue
        is_last_of_section = (idx == len(page_records) - 1) or page_records[idx + 1]["starts_h1"]
        if rec["fill_pct"] < 55.0 and not is_last_of_section:
            first_txt = rec["content_lines"][0]["raw_text"][:40] if rec["content_lines"] else ""
            last_txt = rec["content_lines"][-1]["raw_text"][:40] if rec["content_lines"] else ""
            underfilled_pages.append(
                {
                    "pdf_page": rec["pno"] + 1,
                    "label": rec["label"],
                    "fill_pct": rec["fill_pct"],
                    "first": first_txt,
                    "last": last_txt,
                }
            )

    # Also scan report.tex for any leftover old Hình/Bảng X.Y labels (only for generated PDF)
    if not is_ref and TEX_PATH.exists():
        tex_txt = TEX_PATH.read_text(encoding="utf-8", errors="replace")
        for m in old_ref_re.finditer(tex_txt):
            hit = " ".join(m.group(0).split())
            old_refs.append(f"report.tex: {hit}")

    # Validate in-text figure/table references on body pages against extracted captions
    max_fig = max(fig_caps_by_num.keys()) if fig_caps_by_num else 0
    max_tab = max(tab_caps_by_num.keys()) if tab_caps_by_num else 0
    invalid_in_text_refs: list[str] = []
    for ref in in_text_refs:
        kind, num = ref["kind"], ref["num"]
        if kind == "Hình":
            ok = 1 <= num <= max_fig and num in fig_caps_by_num
        else:
            ok = 1 <= num <= max_tab and num in tab_caps_by_num
        if not ok:
            invalid_in_text_refs.append(f"P{ref['pdf_page']}({ref['label']}): {kind} {num}")

    # Semantic pair checks: verify key paragraphs point to the intended caption
    def _nospace(s: str) -> str:
        return re.sub(r"\s+", "", s).lower()

    semantic_specs = [
        ("component diagram -> figure", "được nối với nhau như", "Hình", "Sơ đồ kiến trúc thành phần"),
        ("sequence diagram -> figure", "âm thanh đi từ ứng dụng qua máy chủ tới Gemini Live", "Hình", "Tuần tự một lượt hỏi đáp có tra cứu"),
        ("state machine -> figure", "máy trạng thái hữu hạn", "Hình", "Biểu đồ trạng thái của phiên"),
        ("character poses -> figure", "Nhân vật có sáu dáng", "Hình", "Sáu dáng của nhân vật"),
        ("chat screen -> figure", "Tết Nguyên Đán có ý nghĩa gì", "Hình", "Màn Trò chuyện qua các trạng thái"),
        ("threshold dist -> figure", "Điểm top-1 của câu trong knowledge base", "Hình", "Phân bố điểm top-1"),
    ]
    semantic_failures: list[str] = []
    if not is_ref:
        for pair_name, para_clue, req_kind, cap_clue in semantic_specs:
            p_key = _nospace(para_clue)
            c_key = _nospace(cap_clue)
            matched_blocks = [bb for bb in body_blocks if p_key in _nospace(bb["text"])]
            if not matched_blocks:
                semantic_failures.append(f"{pair_name}: paragraph not found")
                continue
            pair_ok = False
            found_targets: list[str] = []
            for bb in matched_blocks:
                for rm in in_text_ref_re.finditer(bb["text"]):
                    k = "Hình" if rm.group(1).lower() == "hình" else "Bảng"
                    n = int(rm.group(2))
                    if k != req_kind:
                        continue
                    caps = fig_caps_by_num if k == "Hình" else tab_caps_by_num
                    cap_txt = caps.get(n, "")
                    found_targets.append(f"{k} {n} ({cap_txt[:35]})")
                    if c_key in _nospace(cap_txt):
                        pair_ok = True
                        break
                if pair_ok:
                    break
            if not pair_ok:
                semantic_failures.append(f"{pair_name}: refs={found_targets or 'none'}")

    # Check Overfull \hbox > 5pt in report.log (only for generated PDF)
    overfull_bad: list[str] = []
    missing_chars: list[str] = []
    if not is_ref and LOG_PATH.exists():
        log_txt = LOG_PATH.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", log_txt):
            if float(m.group(1)) > 5.0:
                overfull_bad.append(m.group(0))
        for m in re.finditer(r"Missing character:.*", log_txt):
            missing_chars.append(m.group(0).strip())

    # Font check: only TeXGyreTermes and LMMono allowed
    disallowed_fonts = []
    for f in sorted(embedded_fonts):
        if ("TeXGyreTermes" not in f) and ("LMMono" not in f):
            disallowed_fonts.append(f)

    # Build report table
    results: list[tuple[str, str, str, str]] = []

    def check_num(name: str, val: float | None, target: float, tol: float, count: int = 0) -> None:
        if val is None:
            results.append((name, "N/A", f"{target:.2f} ± {tol:.1f}", "SKIP"))
            return
        ok = abs(val - target) <= tol
        status = "PASS" if ok else "FAIL"
        extra = f" (n={count})" if count else ""
        results.append((name, f"{val:.2f}{extra}", f"{target:.2f} ± {tol:.1f}", status))

    def check_bool(name: str, ok: bool, detail: str, expected: str) -> None:
        results.append((name, detail, expected, "PASS" if ok else "FAIL"))

    check_num("Page width (A4)", med(page_ws), 595.28, 0.5)
    check_num("Page height (A4)", med(page_hs), 841.89, 0.5)
    check_num("Left margin (body x0)", med(left_xs), 85.04, TOL_DIST, len(left_xs))
    check_num("Right margin (body x1)", med(right_xs), 538.58, TOL_DIST, len(right_xs))
    check_num("First body line baseline", med(first_body_ys), 68.65, TOL_DIST, len(first_body_ys))
    check_num("First H1 line baseline", med(first_h1_ys), 75.87, TOL_DIST, len(first_h1_ys))
    check_bool("Bottom text y <= 785.5", max_text_y <= 785.5, f"max={max_text_y:.2f}", "<= 785.5")
    check_num("Page number baseline y", med(pagenum_ys), 815.09, TOL_DIST, len(pagenum_ys))
    check_num("Page number center x", med(pagenum_xs), 311.81, 1.5, len(pagenum_xs))
    check_num("Page number font size", med(pagenum_sizes), 12.95, TOL_SIZE, len(pagenum_sizes))

    check_num("Body font size", med(body_sizes), 12.95, TOL_SIZE, len(body_sizes))
    check_num("Body line spacing", med(body_leadings), 19.43, TOL_DIST, len(body_leadings))
    check_num("Body paragraph indent", med(indents), 28.35, TOL_DIST, len(indents))
    check_num("H1 font size", med(h1_sizes), 17.93, TOL_SIZE, len(h1_sizes))
    check_num("H2 font size", med(h2_sizes), 15.94, TOL_SIZE, len(h2_sizes))
    check_num("H3 font size", med(h3_sizes), 13.95, TOL_SIZE, len(h3_sizes))
    check_num("Figure caption size", med(fig_cap_sizes), 12.95, TOL_SIZE, len(fig_cap_sizes))
    check_num("Table caption size", med(tab_cap_sizes), 10.79, TOL_SIZE, len(tab_cap_sizes))
    check_num("Table cell size", med(tab_cell_sizes), 10.79, TOL_SIZE, len(tab_cell_sizes))
    if note_sizes:
        check_num("Note font size", med(note_sizes), 10.79, TOL_SIZE, len(note_sizes))

    check_num("Gap: H1 -> H2", med(gaps_h1_h2), 40.05, TOL_DIST, len(gaps_h1_h2))
    check_num("Gap: Body -> H2", med(gaps_body_h2), 43.85, TOL_DIST, len(gaps_body_h2))
    check_num("Gap: H2 -> H3", med(gaps_h2_h3), 32.90, TOL_DIST, len(gaps_h2_h3))
    check_num("Gap: H2 -> Body", med(gaps_h2_body), 28.17, TOL_DIST, len(gaps_h2_body))
    check_num("Gap: H3 -> Body", med(gaps_h3_body), 28.17, TOL_DIST, len(gaps_h3_body))
    if gaps_tab_h2:
        check_num("Gap: Table bottom -> H2", med(gaps_tab_h2), 44.05, TOL_DIST, len(gaps_tab_h2))
    if gaps_fig_h3:
        check_num("Gap: Fig caption -> H3", med(gaps_fig_h3), 44.18, TOL_DIST, len(gaps_fig_h3))
    if gaps_fig_h2:
        check_num("Gap: Fig caption -> H2", med(gaps_fig_h2), 46.68, 1.5, len(gaps_fig_h2))

    check_num("Gap: Image bottom -> Fig cap", med(gaps_img_cap), 29.39, TOL_DIST, len(gaps_img_cap))
    check_num("Gap: Fig cap -> Body", med(gaps_cap_body), 37.79, TOL_DIST, len(gaps_cap_body))
    check_bool("Image max size <= 16x17cm", img_max_w <= 454.0 and img_max_h <= 482.5,
               f"{img_max_w:.1f}x{img_max_h:.1f}bp", "<= 453.5x481.9bp")

    check_num("Gap: Body -> Tab cap", med(gaps_body_tabcap), 28.19, TOL_DIST, len(gaps_body_tabcap))
    check_num("Gap: Tab cap -> top rule", med(gaps_tabcap_toprule), 18.61, TOL_DIST, len(gaps_tabcap_toprule))
    check_num("Table total width", med(tab_widths), 445.86, TOL_DIST, len(tab_widths))
    check_num("Table cell leading", med(tab_leadings), 16.06, TOL_DIST, len(tab_leadings))
    check_num("Table 1st baseline below rule", med(tab_first_dy), 11.43, TOL_DIST, len(tab_first_dy))
    check_num("Table cell horiz padding", med(tab_hpad), 3.19, TOL_DIST, len(tab_hpad))
    if repeated_header_has_toprule:
        check_bool("Repeated table header no top rule", not any(repeated_header_has_toprule),
                   f"top_rule_count={sum(repeated_header_has_toprule)}/{len(repeated_header_has_toprule)}", "0")

    check_bool("Embedded fonts Termes+LMMono only", len(disallowed_fonts) == 0,
               f"{len(embedded_fonts)} fonts, bad={disallowed_fonts}", "0 disallowed")
    check_bool("No .notdef / missing glyphs", notdef_hits == 0 and len(missing_chars) == 0,
               f"fffd={notdef_hits}, log_missing={len(missing_chars)}", "0")
    check_bool("All text black", non_black_spans == 0, f"non_black={non_black_spans}", "0")
    check_bool(
        "First para after heading indent",
        first_para_total > 0 and len(first_para_bad) == 0,
        f"{first_para_total - len(first_para_bad)}/{first_para_total} at 113.39±0.6"
        + (f" bad={first_para_bad[:3]}" if first_para_bad else ""),
        "all 113.39 ± 0.6",
    )
    check_bool(
        "No orphaned heading (last 80bp)",
        len(orphan_headings) == 0,
        f"orphans={len(orphan_headings)}" + (f" {orphan_headings[:3]}" if orphan_headings else ""),
        "0",
    )
    check_bool(
        "No lone widow/club body line",
        len(widow_club_hits) == 0,
        f"hits={len(widow_club_hits)}" + (f" {widow_club_hits[:3]}" if widow_club_hits else ""),
        "0",
    )

    if not is_ref:
        check_bool("Cover page has no page number", not cover_has_pagenum,
                   f"has_pnum={cover_has_pagenum}", "False")
        check_bool("Front matter Roman numbering", len(roman_pages) > 0 and roman_pages[0][1] == "i",
                   f"roman={len(roman_pages)} ({roman_pages[0][1] if roman_pages else 'none'}..{roman_pages[-1][1] if roman_pages else 'none'})",
                   "starts at i")
        check_bool("Main body Arabic numbering from 1",
                   len(arabic_pages) > 0 and arabic_pages[0][1] == 1 and [p[1] for p in arabic_pages] == list(range(1, len(arabic_pages) + 1)),
                   f"arabic={len(arabic_pages)} (1..{arabic_pages[-1][1] if arabic_pages else 0})",
                   "1..N continuous")
        check_bool("Continuous figure numbering (1..N)", len(fig_nums) > 0 and fig_nums == list(range(1, len(fig_nums) + 1)),
                   f"figs=1..{fig_nums[-1] if fig_nums else 0} (n={len(fig_nums)})", "1..N continuous")
        check_bool("Continuous table numbering (1..N)", len(tab_nums) > 0 and tab_nums == list(range(1, len(tab_nums) + 1)),
                   f"tabs=1..{tab_nums[-1] if tab_nums else 0} (n={len(tab_nums)})", "1..N continuous")
        check_bool("No old Hình/Bảng X.Y labels", len(old_refs) == 0,
                   f"found={len(old_refs)} {old_refs[:5]}", "0")
        check_bool("In-text Hình/Bảng refs valid",
                   len(in_text_refs) > 0 and len(invalid_in_text_refs) == 0,
                   f"refs={len(in_text_refs)}, bad={len(invalid_in_text_refs)}"
                   + (f" {invalid_in_text_refs[:3]}" if invalid_in_text_refs else ""),
                   "all 1..max & exist")
        check_bool("Semantic ref->caption pairs",
                   len(semantic_failures) == 0,
                   f"{len(semantic_specs) - len(semantic_failures)}/{len(semantic_specs)} matched"
                   + (f" fail={semantic_failures[:2]}" if semantic_failures else ""),
                   f"{len(semantic_specs)}/{len(semantic_specs)} matched")
        meta = doc.metadata or {}
        check_bool("PDF metadata title & subject",
                   "Sen Việt" in (meta.get("title") or "") and "Báo cáo đồ án tốt nghiệp" in (meta.get("subject") or ""),
                   f"title={meta.get('title','')[:30]!r}", "matches SPEC")
        toc = doc.get_toc()
        check_bool("PDF bookmarks present", len(toc) >= 20, f"bookmarks={len(toc)}", ">= 20")
        check_bool("No Overfull hbox > 5pt", len(overfull_bad) == 0,
                   f"count={len(overfull_bad)} {overfull_bad[:3]}", "0")

    # Print formatted table
    print(f"=== Format Check: {pdf_path.name} (total={n_pages} pages, roman={len(roman_pages)}, arabic={len(arabic_pages)}) ===")
    print(f"{'Metric':38s} | {'Measured':30s} | {'Target':20s} | Status")
    print("-" * 102)
    fails = 0
    for name, meas, targ, st in results:
        if st == "FAIL":
            fails += 1
        print(f"{name:38s} | {meas:30s} | {targ:20s} | {st}")
    print("-" * 102)
    print(f"Summary: {len(results) - fails}/{len(results)} PASS, {fails} FAIL")
    if not is_ref:
        print(f"Embedded fonts: {sorted(embedded_fonts)}")
        print(f"In-text figure/table references ({len(in_text_refs)}):")
        for ref in in_text_refs:
            caps = fig_caps_by_num if ref["kind"] == "Hình" else tab_caps_by_num
            cap_txt = caps.get(ref["num"], "<MISSING CAPTION>")
            print(f"  - PDF p.{ref['pdf_page']} (page {ref['label']}): {ref['kind']} {ref['num']} -> {ref['kind']} {ref['num']}: {cap_txt}")
        print(f"Under-filled non-final pages (<55%): {len(underfilled_pages)}")
        for up in underfilled_pages:
            print(
                f"  - PDF p.{up['pdf_page']} (page {up['label']}): {up['fill_pct']:.1f}% filled "
                f"| {up['first']!r} .. {up['last']!r}"
            )
    return 1 if fails > 0 else 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", nargs="?", default=None, help="Path to PDF to check")
    ap.add_argument("--ref", action="store_true", help="Check the reference PDF instead")
    args = ap.parse_args()
    if args.ref:
        rc = check_pdf(REF_PDF, is_ref=True)
    else:
        rc = check_pdf(Path(args.pdf) if args.pdf else DEFAULT_PDF, is_ref=False)
    sys.exit(rc)


if __name__ == "__main__":
    main()
