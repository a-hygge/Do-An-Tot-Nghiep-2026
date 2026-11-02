// Dựng bản DOCX của báo cáo từ cấu trúc nội dung (model.json) do build_report.py xuất ra.
// Chạy: node build_docx.js <model.json> <thư mục gốc chứa figs và diagrams> <tệp .docx ra>
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType, BorderStyle,
  AlignmentType, HeadingLevel, LevelFormat, Header, Footer, PageNumber, TableOfContents, StyleLevel, VerticalAlign,
  PageBorderDisplay, PageBorderOffsetFrom, PageBorderZOrder,
} = require("docx");

const [modelPath, baseDir, outPath] = process.argv.slice(2);
const MODEL = JSON.parse(fs.readFileSync(modelPath, "utf-8"));

const FONT = "Times New Roman";
const MONO = "Courier New";
const GREEN = "2F7D68", PRIMARY = "3F8F7A", TEXT = "1F2D2A", MUTED = "5F7A70", TINT = "E3F3EA", LINE = "B9D6CB";
const BODY = 23; // 11,5 pt (đơn vị nửa điểm)
const PAGE = { w: 11906, h: 16838, top: 1304, bottom: 1247, left: 1701, right: 1134 };
const TEXT_W = PAGE.w - PAGE.left - PAGE.right; // 9071 DXA (16 cm)
const PX_PER_CM = 37.795;

// ---------- văn bản có đánh dấu (<b>, <i>, <font name='MONO'>, <br/>) -> TextRun ----------
const decode = (s) =>
  s.replace(/&nbsp;/g, " ").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&amp;/g, "&");

function runs(text, base = {}) {
  const out = [];
  let bold = !!base.bold, italics = !!base.italics, mono = false;
  const parts = text.split(/(<\/?b>|<\/?i>|<font name='MONO'>|<\/font>|<br\s*\/?>)/);
  for (const p of parts) {
    if (!p) continue;
    if (p === "<b>") bold = true;
    else if (p === "</b>") bold = !!base.bold;
    else if (p === "<i>") italics = true;
    else if (p === "</i>") italics = !!base.italics;
    else if (p === "<font name='MONO'>") mono = true;
    else if (p === "</font>") mono = false;
    else if (/^<br/.test(p)) out.push(new TextRun({ break: 1 }));
    else {
      const size = base.size || BODY;
      out.push(new TextRun({
        text: decode(p), bold, italics, color: base.color,
        font: mono ? MONO : undefined, size: mono ? size - 2 : size,
      }));
    }
  }
  return out;
}

const para = (text, opts = {}) =>
  new Paragraph({
    alignment: opts.align ?? AlignmentType.JUSTIFIED,
    style: opts.style,
    keepNext: opts.keepNext,
    pageBreakBefore: opts.pageBreakBefore,
    spacing: opts.spacing,
    children: runs(text, opts.run || {}),
  });

// ---------- bảng ----------
function dxaWidths(ratios) {
  const sum = ratios.reduce((a, b) => a + b, 0);
  const w = ratios.map((r) => Math.floor((TEXT_W * r) / sum));
  w[w.length - 1] += TEXT_W - w.reduce((a, b) => a + b, 0);
  return w;
}

function makeTable(item) {
  const widths = dxaWidths(item.widths);
  const border = { style: BorderStyle.SINGLE, size: 4, color: LINE };
  const borders = { top: border, bottom: border, left: border, right: border };
  const center = new Set(item.center || []);
  const rows = item.rows.map((row, r) => {
    const isHeader = item.header && r === 0;
    return new TableRow({
      tableHeader: isHeader,
      cantSplit: true,
      children: row.map((cell, c) =>
        new TableCell({
          width: { size: widths[c], type: WidthType.DXA },
          borders,
          verticalAlign: VerticalAlign.TOP,
          margins: { top: 50, bottom: 50, left: 90, right: 90 },
          shading: isHeader ? { fill: TINT, type: ShadingType.CLEAR, color: "auto" } : undefined,
          children: [new Paragraph({
            alignment: center.has(c) ? AlignmentType.CENTER : AlignmentType.LEFT,
            spacing: { line: 264, after: 0 },
            children: runs(cell, { size: 21, bold: isHeader }),
          })],
        })),
    });
  });
  const out = [];
  if (item.caption) out.push(new Paragraph({ style: "TableCaption", keepNext: true, children: runs(item.caption, { italics: true, size: 22, color: MUTED }) }));
  out.push(new Table({ width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: widths, rows }));
  out.push(new Paragraph({ spacing: { before: 0, after: 120 }, children: [] }));
  return out;
}

// ---------- hình ----------
function makeFigure(item) {
  const file = path.join(baseDir, item.path);
  const data = fs.readFileSync(file);
  return [
    new Paragraph({
      alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 0 },
      children: [new ImageRun({
        type: "png", data,
        transformation: { width: Math.round(item.w_cm * PX_PER_CM), height: Math.round(item.h_cm * PX_PER_CM) },
        altText: { title: item.caption, description: item.caption, name: path.basename(file) },
      })],
    }),
    new Paragraph({ style: "FigureCaption", children: runs(item.caption, { italics: true, size: 22, color: MUTED }) }),
  ];
}

// ---------- trang bìa ----------
function cover() {
  const c = (text, o = {}) =>
    new Paragraph({
      alignment: AlignmentType.CENTER, spacing: { before: o.before ?? 0, after: o.after ?? 0, line: o.line },
      children: [new TextRun({ text, bold: o.bold, italics: o.italics, size: o.size || 28, color: o.color || TEXT })],
    });
  const dots = (n) => ".".repeat(n);
  const noBorder = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const nb = { top: noBorder, bottom: noBorder, left: noBorder, right: noBorder };
  const infoRows = ["Sinh viên thực hiện", "Mã số sinh viên", "Lớp", "Giảng viên hướng dẫn", "Niên khoá"].map(
    (label) =>
      new TableRow({
        children: [
          new TableCell({
            width: { size: 3300, type: WidthType.DXA }, borders: nb, margins: { top: 50, bottom: 50, left: 0, right: 60 },
            children: [new Paragraph({ children: [new TextRun({ text: label, bold: true, size: 26 })] })],
          }),
          new TableCell({
            width: { size: 5200, type: WidthType.DXA }, borders: nb, margins: { top: 50, bottom: 50, left: 60, right: 0 },
            children: [new Paragraph({ children: [new TextRun({ text: ": " + dots(40), size: 26 })] })],
          }),
        ],
      }));
  const mascot = fs.readFileSync(path.join(baseDir, "figs", "cover_mascot.png"));
  return [
    c("TRƯỜNG " + dots(40), { bold: true, size: 28, before: 120 }),
    c("KHOA " + dots(40), { bold: true, size: 28, before: 60 }),
    c("BÁO CÁO ĐỒ ÁN TỐT NGHIỆP", { bold: true, size: 32, color: MUTED, before: 360, after: 240 }),
    c("SEN VIỆT", { bold: true, size: 68, color: GREEN, after: 80 }),
    c("TRỢ LÝ GIỌNG NÓI HỎI ĐÁP VỀ VĂN HOÁ, LỊCH SỬ VÀ PHÁP LUẬT VIỆT NAM", { bold: true, size: 30 }),
    c("SỬ DỤNG GEMINI LIVE VÀ RAG (RETRIEVAL-AUGMENTED GENERATION)", { bold: true, size: 30, after: 240 }),
    new Paragraph({
      alignment: AlignmentType.CENTER, spacing: { after: 240 },
      children: [new ImageRun({
        type: "png", data: mascot,
        transformation: { width: Math.round(4.6 * PX_PER_CM), height: Math.round((4.6 * 1097 / 675) * PX_PER_CM) },
        altText: { title: "Nhân vật Sen Việt", description: "Nhân vật hướng dẫn viên Sen Việt, dáng chào", name: "cover_mascot.png" },
      })],
    }),
    new Table({
      alignment: AlignmentType.CENTER, width: { size: 8500, type: WidthType.DXA }, columnWidths: [3300, 5200],
      borders: { top: noBorder, bottom: noBorder, left: noBorder, right: noBorder, insideHorizontal: noBorder, insideVertical: noBorder },
      rows: infoRows,
    }),
    c("......, tháng 12 năm 2026", { italics: true, size: 26, color: MUTED, before: 300 }),
  ];
}

// ---------- thân báo cáo ----------
const numberedLists = []; // mỗi danh sách đánh số một cấu hình riêng để mỗi danh sách bắt đầu lại từ 1
const body = [];
for (const item of MODEL) {
  switch (item.t) {
    case "front": {
      const t = item.text;
      const breakBefore = ["TÓM TẮT", "MỤC LỤC", "DANH MỤC HÌNH"].includes(t);
      body.push(new Paragraph({
        style: "Front", pageBreakBefore: breakBefore, spacing: { before: t === "ABSTRACT" || t === "DANH MỤC BẢNG" ? 360 : 0, after: 200 },
        children: [new TextRun(t)],
      }));
      if (t === "MỤC LỤC") body.push(new TableOfContents("Mục lục", { hyperlink: true, headingStyleRange: "1-2" }));
      if (t === "DANH MỤC HÌNH") body.push(new TableOfContents("Danh mục hình", { hyperlink: true, stylesWithLevels: [new StyleLevel("FigureCaption", 3)] }));
      if (t === "DANH MỤC BẢNG") body.push(new TableOfContents("Danh mục bảng", { hyperlink: true, stylesWithLevels: [new StyleLevel("TableCaption", 3)] }));
      break;
    }
    case "p":
      if (item.style === "note") body.push(new Paragraph({ style: "Note", alignment: AlignmentType.JUSTIFIED, children: runs(item.text, { italics: true, size: 21, color: MUTED }) }));
      else body.push(para(item.text));
      break;
    case "sign":
      body.push(new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { before: 240 }, children: runs(item.text, { italics: true }) }));
      break;
    case "h1":
      body.push(new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: /^(CHƯƠNG 1[.]|TÀI LIỆU|PHỤ LỤC)/.test(item.text), children: [new TextRun(item.text)] }));
      break;
    case "h2": body.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(item.text)] })); break;
    case "h3": body.push(new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(item.text)] })); break;
    case "bullets":
      for (const t of item.items)
        body.push(new Paragraph({ numbering: { reference: "bullets", level: 0 }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 70 }, children: runs(t) }));
      break;
    case "numbered": {
      const ref = `num${numberedLists.length}`;
      numberedLists.push(ref);
      for (const t of item.items)
        body.push(new Paragraph({ numbering: { reference: ref, level: 0 }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 70 }, children: runs(t) }));
      break;
    }
    case "table": body.push(...makeTable(item)); break;
    case "figure": body.push(...makeFigure(item)); break;
    case "ref":
      body.push(new Paragraph({ style: "RefItem", children: runs(`[${item.n}]  ${item.text}`, { size: 23 }) }));
      break;
    default:
      throw new Error("Loại mục không biết: " + item.t);
  }
}

// ---------- tài liệu ----------
const heading = (id, name, size, o = {}) => ({
  id, name, basedOn: "Normal", next: "Normal", quickFormat: true,
  run: { font: FONT, size, bold: true, italics: o.italics, color: o.color || GREEN },
  paragraph: { spacing: { before: o.before ?? 0, after: o.after ?? 0 }, keepNext: true, keepLines: true, outlineLevel: o.outline, pageBreakBefore: o.pageBreakBefore },
});

const doc = new Document({
  creator: "",
  title: "Sen Việt: trợ lý giọng nói hỏi đáp văn hoá, lịch sử, pháp luật Việt Nam",
  subject: "Báo cáo đồ án tốt nghiệp",
  keywords: "speech-to-speech, RAG, Gemini Live, Android",
  features: { updateFields: true },
  styles: {
    default: {
      document: { run: { font: FONT, size: BODY, color: TEXT, language: { value: "vi-VN" } }, paragraph: { spacing: { line: 331, after: 100 } } },
    },
    paragraphStyles: [
      heading("Heading1", "Heading 1", 34, { before: 480, after: 240, outline: 0 }),
      heading("Heading2", "Heading 2", 27, { before: 240, after: 80, outline: 1 }),
      heading("Heading3", "Heading 3", 24, { before: 140, after: 40, outline: 2, italics: true, color: TEXT }),
      { id: "Front", name: "Front heading", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 32, bold: true, color: GREEN },
        paragraph: { alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 0, after: 200 } } },
      { id: "FigureCaption", name: "Figure caption", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 22, italics: true, color: MUTED },
        paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 60, after: 200 } } },
      { id: "TableCaption", name: "Table caption", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 22, italics: true, color: MUTED },
        paragraph: { alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 140, after: 60 } } },
      { id: "TOC1", name: "toc 1", basedOn: "Normal", next: "Normal", uiPriority: 39,
        run: { font: FONT, size: 22, bold: true }, paragraph: { spacing: { before: 60, after: 10, line: 250 }, alignment: AlignmentType.LEFT } },
      { id: "TOC2", name: "toc 2", basedOn: "Normal", next: "Normal", uiPriority: 39,
        run: { font: FONT, size: 21 }, paragraph: { spacing: { before: 0, after: 0, line: 245 }, indent: { left: 280 }, alignment: AlignmentType.LEFT } },
      { id: "TOC3", name: "toc 3", basedOn: "Normal", next: "Normal", uiPriority: 39,
        run: { font: FONT, size: 21 }, paragraph: { spacing: { before: 0, after: 0, line: 250 }, alignment: AlignmentType.LEFT } },
      { id: "Note", name: "Note", basedOn: "Normal", quickFormat: true,
        run: { font: FONT, size: 21, italics: true, color: MUTED }, paragraph: { spacing: { after: 140 } } },
      { id: "RefItem", name: "Reference item", basedOn: "Normal", quickFormat: true,
        run: { font: FONT, size: 23 }, paragraph: { alignment: AlignmentType.LEFT, indent: { left: 440, hanging: 440 }, spacing: { after: 90 } } },
    ],
  },
  numbering: {
    config: [
      { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 460, hanging: 280 } }, run: { color: PRIMARY } } }] },
      ...numberedLists.map((reference) => ({ reference, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 500, hanging: 340 } } } }] })),
    ],
  },
  sections: [
    {
      properties: {
        page: {
          size: { width: PAGE.w, height: PAGE.h },
          margin: { top: 1000, bottom: 1000, left: 1300, right: 1300 },
          borders: {
            pageBorders: { display: PageBorderDisplay.ALL_PAGES, offsetFrom: PageBorderOffsetFrom.PAGE, zOrder: PageBorderZOrder.FRONT },
            pageBorderTop: { style: BorderStyle.DOUBLE, size: 12, color: PRIMARY, space: 28 },
            pageBorderBottom: { style: BorderStyle.DOUBLE, size: 12, color: PRIMARY, space: 28 },
            pageBorderLeft: { style: BorderStyle.DOUBLE, size: 12, color: PRIMARY, space: 28 },
            pageBorderRight: { style: BorderStyle.DOUBLE, size: 12, color: PRIMARY, space: 28 },
          },
        },
      },
      children: cover(),
    },
    {
      properties: {
        page: { size: { width: PAGE.w, height: PAGE.h }, margin: { top: PAGE.top, bottom: PAGE.bottom, left: PAGE.left, right: PAGE.right, header: 600, footer: 500 } },
      },
      headers: {
        default: new Header({ children: [new Paragraph({
          border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: LINE, space: 4 } },
          spacing: { after: 0 },
          children: [new TextRun({ text: "Báo cáo đồ án tốt nghiệp  |  Sen Việt: trợ lý giọng nói về văn hoá, lịch sử, pháp luật Việt Nam", italics: true, size: 19, color: MUTED })],
        })] }),
      },
      footers: {
        default: new Footer({ children: [new Paragraph({
          alignment: AlignmentType.RIGHT,
          border: { top: { style: BorderStyle.SINGLE, size: 4, color: LINE, space: 4 } },
          children: [new TextRun({ children: [PageNumber.CURRENT], size: 21 })],
        })] }),
      },
      children: body,
    },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(outPath, buf);
  console.log("docx ok", Math.round(buf.length / 1024), "KB");
});
