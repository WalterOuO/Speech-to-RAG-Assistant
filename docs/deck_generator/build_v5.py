"""Patch the user's hand-edited v3 deck (python-pptx): replace slide 13 with four system-architecture slides,
rewrite the RAGAS metric table on slide 15, drop slide 16. Usage: python build_v4.py v3.pptx out.pptx
The layout helpers (new_slide ... footnote) are pasted in from build3.py by the build command in README.md.
"""
import copy
import re
import sys

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

SRC, OUT = sys.argv[1], sys.argv[2]

DARK = RGBColor(0x3F, 0x42, 0x52)
TEXT = RGBColor(0x33, 0x33, 0x33)
MUTED = RGBColor(0x7A, 0x7D, 0x8C)
YELLOW = RGBColor(0xF1, 0xC2, 0x32)
YELLOW_SOFT = RGBColor(0xFD, 0xF3, 0xD2)
RED = RGBColor(0xC0, 0x39, 0x2B)
GREEN = RGBColor(0x2E, 0x7D, 0x5B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xD5, 0xD7, 0xDE)
ROW_ALT = RGBColor(0xF6, 0xF6, 0xF8)
FONT = "Arial"

prs = Presentation(SRC)
slides = list(prs.slides)
TITLE0 = "評估指標 1：ASR"
TEMPLATE = next(sl for sl in slides if any(sh.has_text_frame and sh.text_frame.text.strip() == TITLE0 for sh in sl.shapes))
T_TITLE = next(sh for sh in TEMPLATE.shapes if sh.has_text_frame and sh.text_frame.text.strip() == TITLE0)
T_LINE = next(sh for sh in TEMPLATE.shapes if sh.shape_type == 9)
T_NUM = next(sh for sh in TEMPLATE.shapes if sh.is_placeholder and sh.placeholder_format.idx == 12)

def new_slide(title: str):
    s = prs.slides.add_slide(prs.slide_layouts[0])
    for ph in list(s.placeholders):
        ph._element.getparent().remove(ph._element)
    tree = s.shapes._spTree
    for src in (T_NUM, T_TITLE, T_LINE):
        tree.append(copy.deepcopy(src._element))
    box = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip() == TITLE0)
    box.width = Inches(8.6)
    p = box.text_frame.paragraphs[0]
    p.runs[0].text = title
    for r in p.runs[1:]:
        r._r.getparent().remove(r._r)
    for extra in box.text_frame.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)
    return s


def _run(p, text, size=14, bold=False, color=TEXT, italic=False):
    r = p.add_run()
    r.text = re.sub(r"(?<![\w.])-(?=\d)", "−", text)  # a typographic minus on every signed number
    f = r.font
    f.name, f.size, f.bold, f.italic = FONT, Pt(size), bold, italic
    f.color.rgb = color
    return r


def text(s, x, y, w, h, lines, size=14, color=TEXT, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT, gap=4, name=None):
    """lines: str | list of str | list of (text, opts) | list of list-of-runs. opts: size, bold, color, bullet, level."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    if isinstance(lines, str):
        lines = [lines]
    expanded = []  # a "\n" inside a plain string becomes its own paragraph (keeps alignment per line)
    for line in lines:
        t, o = (line if isinstance(line, tuple) else (line, {}))
        if isinstance(t, str) and "\n" in t:
            expanded += [(part, o) for part in t.split("\n")]
        else:
            expanded.append(line)
    lines = expanded
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(gap)
        opts = {}
        if isinstance(line, tuple):
            line, opts = line
        runs = line if isinstance(line, list) else [(line, {})]
        if opts.get("bullet"):
            _bullet(p, opts.get("level", 0))
        for t, ro in runs:
            o = {"size": size, "color": color, **{k: v for k, v in opts.items() if k in ("size", "bold", "color", "italic")}, **ro}
            _run(p, t, o["size"], o.get("bold", False), o["color"], o.get("italic", False))
    return tb


def _bullet(p, level=0):
    pPr = p._p.get_or_add_pPr()
    indent = 0.18 + 0.22 * level
    pPr.set("marL", str(int(Inches(indent))))
    pPr.set("indent", str(int(-Inches(0.16))))
    for tag in ("a:buNone", "a:buChar", "a:buAutoNum"):
        for el in pPr.findall(qn(tag)):
            pPr.remove(el)
    bu = etree.SubElement(pPr, qn("a:buChar"))
    bu.set("char", "•" if level == 0 else "–")


def box(s, x, y, w, h, fill=WHITE, line=LINE, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06, name=None):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        sh.name = name
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(0.75)
    sh.shadow.inherit = False
    sh.text_frame.text = ""
    return sh


def badge(s, x, y, label, d=0.36, fill=YELLOW, color=DARK, size=13):
    c = box(s, x, y, d, d, fill=fill, line=None, shape=MSO_SHAPE.OVAL)
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    _run(p, label, size, True, color)
    return c


def card(s, x, y, w, h, head, body, num=None, size=12, fill=WHITE):
    box(s, x, y, w, h, fill=fill)
    tx = x + 0.15
    if num is not None:
        badge(s, x + 0.15, y + 0.14, num)
        tx = x + 0.6
    text(s, tx, y + 0.12, x + w - tx - 0.1, 0.42, [(head, {"bold": True, "size": 14, "color": DARK})],
         anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.15, y + 0.6, w - 0.3, h - 0.7, body, size=size)


def arrow(s, x1, y1, x2, y2, color=MUTED):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(1.5)
    ln = c.line._get_or_add_ln()
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    return c


def table(s, x, y, w, rows, col_w=None, size=11, head_size=11, row_h=0.3, highlight=None, bold_cols=(), left_cols=(0,)):
    nr, nc = len(rows), len(rows[0])
    gt = s.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(row_h * nr))
    t = gt.table
    tblPr = t._tbl.tblPr
    for attr in ("bandRow", "firstRow"):
        tblPr.set(attr, "0")
    style = tblPr.find(qn("a:tableStyleId"))
    if style is not None:
        style.text = "{5940675A-B579-460E-94D1-54222C63F5DA}"  # No Style, Table Grid
    if col_w:
        for i, cw in enumerate(col_w):
            t.columns[i].width = Inches(cw)
    for r, row in enumerate(rows):
        t.rows[r].height = Inches(row_h)
        for c, val in enumerate(row):
            cell = t.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = DARK
            elif highlight and r in highlight:
                cell.fill.fore_color.rgb = YELLOW_SOFT
            else:
                cell.fill.fore_color.rgb = WHITE if r % 2 else ROW_ALT
            tf = cell.text_frame
            tf.word_wrap = True
            color = WHITE if r == 0 else TEXT
            val_color = color
            if r > 0 and isinstance(val, tuple):
                val, val_color = val
            for k, part in enumerate(str(val).split("\n")):
                p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
                p.alignment = PP_ALIGN.LEFT if c in left_cols else PP_ALIGN.CENTER
                small = k > 0  # second line of a cell: the interval, smaller and muted
                _run(p, part, (size - 1.5) if small else (head_size if r == 0 else size), r == 0 or c in bold_cols,
                     MUTED if small and r > 0 else val_color)
            _cell_border(cell)
    return t


def _cell_border(cell):
    tcPr = cell._tc.get_or_add_tcPr()
    edges = ("a:lnL", "a:lnR", "a:lnT", "a:lnB")
    for edge in edges:
        for el in tcPr.findall(qn(edge)):
            tcPr.remove(el)
    for i, edge in enumerate(edges):  # borders come first in tcPr, before the fill
        ln = etree.Element(qn(edge))
        ln.set("w", "6350")
        fill = etree.SubElement(ln, qn("a:solidFill"))
        clr = etree.SubElement(fill, qn("a:srgbClr"))
        clr.set("val", "D5D7DE")
        tcPr.insert(i, ln)


def _runs(sh):
    """Every text run in a shape, its table cells and its group children."""
    if sh.shape_type == 6:  # group
        for c in sh.shapes:
            yield from _runs(c)
        return
    frames = [sh.text_frame] if sh.has_text_frame else []
    if getattr(sh, "has_table", False) and sh.has_table:
        frames += [c.text_frame for row in sh.table.rows for c in row.cells]
    for tf in frames:
        for p in tf.paragraphs:
            yield from p.runs


def style_table(t):
    """Give an existing table the deck's table look; keeps its text, sizes and highlight colours."""
    if len(t.rows) < 2 or len(t.columns) < 2:
        return
    tblPr = t._tbl.tblPr
    for attr in ("bandRow", "firstRow", "bandCol", "firstCol", "lastRow", "lastCol"):
        tblPr.set(attr, "0")
    for r, row in enumerate(t.rows):
        for cell in row.cells:
            cell.fill.solid()
            cell.fill.fore_color.rgb = DARK if r == 0 else (WHITE if r % 2 else ROW_ALT)
            for p in cell.text_frame.paragraphs:
                for run in p.runs:
                    if r == 0:
                        run.font.color.rgb = WHITE
                        run.font.bold = True
            _cell_border(cell)


def restyle(slide):
    """Deck-wide consistency for slides whose content must not change: Arial text, deck-style tables."""
    for sh in slide.shapes:
        for run in _runs(sh):
            if run.font.name and run.font.name not in ("Arial", "Courier New"):
                run.font.name = FONT
        if getattr(sh, "has_table", False) and sh.has_table:
            style_table(sh.table)


def copy_notes(src, dst):
    if src.has_notes_slide and src.notes_slide.notes_text_frame.text.strip():
        notes(dst, src.notes_slide.notes_text_frame.text)


def divider(title, kicker=(), sub=(), num=None, title_size=34, src=None, lines=None):
    """Section divider in the deck style: centred title, yellow bar, subtitle; texts kept verbatim."""
    s = prs.slides.add_slide(prs.slide_layouts[0])
    for ph in list(s.placeholders):
        ph._element.getparent().remove(ph._element)
    s.shapes._spTree.append(copy.deepcopy(T_NUM._element))
    n_lines = lines or title.count("\n") + 1
    total = (0.95 if num is not None else 0) + (0.35 * len(kicker) + 0.1 if kicker else 0) \
        + 0.62 * n_lines * title_size / 34 + 0.19 + (0.25 + 0.45 * len(sub) if sub else 0)
    y = max(0.9, (5.625 - total) / 2 - 0.1)
    if num is not None:
        badge(s, 4.6, y, num, d=0.8, size=28)
        y += 0.95
    if kicker:
        text(s, 0.8, y, 8.4, 0.35 * len(kicker), [(k, {"size": 16, "bold": True, "color": MUTED}) for k in kicker],
             align=PP_ALIGN.CENTER, gap=0)
        y += 0.35 * len(kicker) + 0.1
    lines = lines or title.count("\n") + 1
    th = 0.62 * lines * title_size / 34
    text(s, 0.6, y, 8.8, th, [(title, {"size": title_size, "bold": True, "color": DARK})], align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE, gap=0)
    y += th + 0.12
    box(s, 4.4, y, 1.2, 0.07, fill=YELLOW, line=None, shape=MSO_SHAPE.RECTANGLE)
    if sub:
        text(s, 0.6, y + 0.25, 8.8, 0.45 * len(sub), [(t, {"size": 18, "color": TEXT}) for t in sub],
             align=PP_ALIGN.CENTER, gap=2)
    if src is not None:
        copy_notes(src, s)
    return s


def node(s, x, y, w, h, head, sub="", fill=WHITE, head_size=12, sub_size=10):
    box(s, x, y, w, h, fill=fill)
    text(s, x + 0.05, y + 0.06, w - 0.1, 0.3, [(head, {"bold": True, "size": head_size, "color": DARK})],
         align=PP_ALIGN.CENTER)
    if sub:
        text(s, x + 0.05, y + 0.38, w - 0.1, h - 0.42, [(sub, {"size": sub_size, "color": TEXT})], align=PP_ALIGN.CENTER,
             gap=0)


def hbars(s, x, y, w, cats, series, lo, hi, row_h=0.62, bar_h=0.16, step=0.02, fmt="{:+.3f}", tick_fmt="{:+.2f}"):
    """Horizontal diverging bars drawn with shapes (renders the same in PowerPoint, Google Slides, LibreOffice).
    series: [(label, color, [value per category])]; a grid line every `step`."""
    label_w = 1.25
    px0, px1 = x + label_w, x + w - 0.55
    X = lambda v: px0 + (v - lo) / (hi - lo) * (px1 - px0)
    top, bottom = y, y + row_h * len(cats)
    for k in range(int(round((hi - lo) / step)) + 1):
        v = lo + k * step
        zero = abs(v) < step / 1000
        g = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(X(v)), Inches(top), Inches(X(v)), Inches(bottom))
        g.line.color.rgb = DARK if zero else LINE
        g.line.width = Pt(1.25 if zero else 0.5)
        text(s, X(v) - 0.3, bottom + 0.02, 0.6, 0.25, [("0" if zero else tick_fmt.format(v), {"size": 9, "color": MUTED})],
             align=PP_ALIGN.CENTER)
    for i, cat in enumerate(cats):
        cy = top + i * row_h
        text(s, x, cy, label_w - 0.1, row_h, [(cat, {"size": 12, "bold": True, "color": DARK})], anchor=MSO_ANCHOR.MIDDLE)
        for j, (_, color, vals) in enumerate(series):
            v = vals[i]
            by = cy + 0.08 + j * (bar_h + 0.02)
            a, b = sorted((X(0), X(v)))
            box(s, a, by, max(b - a, 0.01), bar_h, fill=color, line=None, shape=MSO_SHAPE.RECTANGLE)
            tx = b + 0.04 if v >= 0 else a - 0.5
            text(s, tx, by - 0.05, 0.48, bar_h + 0.1, [(fmt.format(v), {"size": 8, "color": TEXT})],
                 align=PP_ALIGN.LEFT if v >= 0 else PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
    lx = x + label_w
    for j, (label, color, _) in enumerate(series):
        box(s, lx + j * 1.45, bottom + 0.32, 0.14, 0.14, fill=color, line=None, shape=MSO_SHAPE.RECTANGLE)
        text(s, lx + j * 1.45 + 0.18, bottom + 0.25, 1.3, 0.28, [(label, {"size": 10, "color": TEXT})])


def notes(s, body: str):
    s.notes_slide.notes_text_frame.text = body.strip()


def stat(s, x, y, w, value, label, color=DARK, vsize=30):
    text(s, x, y, w, 0.55, [(value, {"bold": True, "size": vsize, "color": color})], align=PP_ALIGN.CENTER)
    text(s, x, y + 0.58, w, 0.5, [(label, {"size": 11, "color": MUTED})], align=PP_ALIGN.CENTER)


def footnote(s, t):
    text(s, 0.8, 5.12, 6.6, 0.3, [(t, {"size": 10, "color": MUTED})])


# ---------------------------------------------------------------- v5 edits on top of v4 (round of review comments)
EMU = 914400
S = list(prs.slides)
sl = lambda n: S[n - 1]  # v4 numbering


def title_box(s):
    return next(sh for sh in s.shapes if sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05 and abs(sh.left / EMU - 0.79) < 0.05)


def title_of(s):
    return title_box(s).text_frame.text.strip()


def retitle(s, t):
    p = title_box(s).text_frame.paragraphs[0]
    p.runs[0].text = t
    for r in p.runs[1:]:
        r._r.getparent().remove(r._r)


def drop_shapes(s, pred):
    for sh in [sh for sh in s.shapes if pred(sh)]:
        sh._element.getparent().remove(sh._element)


def clear_body(s):
    tb = title_box(s)
    drop_shapes(s, lambda sh: sh._element is not tb._element and not sh.is_placeholder and not (sh.shape_type == 9 and abs(sh.top / EMU - 1.14) < 0.03))


def set_cell(cell, t, color=None):
    p = cell.text_frame.paragraphs[0]
    p.runs[0].text = t
    for r in p.runs[1:]:
        r._r.getparent().remove(r._r)
    if color is not None:
        p.runs[0].font.color.rgb = color


def label(s, x, y, num, t, w=8.0):
    badge(s, x, y, num, d=0.3, size=11)
    text(s, x + 0.4, y - 0.02, w, 0.34, [(t, {"bold": True, "size": 13, "color": DARK})], anchor=MSO_ANCHOR.MIDDLE)


expect = {9: "評估資料集", 18: "評估指標 2：RAGAS", 21: "data_opt：四個逐字稿實驗", 22: "規則 1：ASR 指標", 23: "規則 2：RAG 護欄",
          24: "為什麼 qwen 拒答", 25: "關鍵發現", 26: "效果穩不穩", 27: "data_opt 的結論", 28: "retrieval_opt：先找出",
          29: "策略：對症", 30: "四個變體", 31: "retrieval_opt：各版本的分數", 32: "各功能的貢獻", 33: "和 baseline 比",
          34: "驗證：摘要要配上 reranker", 35: "retrieval_opt 的拒答", 36: "決定：retrieval_opt = V4", 41: "系統實測",
          52: "data_opt：各版本在三組", 54: "專案總覽", 4: "專案總覽", 8: "評估流程", 17: "評估指標 1：ASR",
          19: "怎麼判斷是真的進步"}
for n, t in expect.items():
    assert title_of(sl(n)).startswith(t), (n, title_of(sl(n)))

# ---- data_opt is called ASR_opt everywhere in the deck
for s in S:
    for sh in s.shapes:
        frames = [sh.text_frame] if sh.has_text_frame else []
        if sh.has_table:
            frames += [c.text_frame for row in sh.table.rows for c in row.cells]
        for tf in frames:
            for p in tf.paragraphs:
                for r in p.runs:
                    if "data_opt" in r.text:
                        r.text = r.text.replace("data_opt", "ASR_opt")
    if s.has_notes_slide:
        tf = s.notes_slide.notes_text_frame
        if "data_opt" in tf.text:
            tf.text = tf.text.replace("data_opt", "ASR_opt")

# ---- 9: dataset facts instead of the outdated per-episode example
s = sl(9)
drop_shapes(s, lambda sh: (sh.has_text_frame and sh.text_frame.text.startswith("例：各集的題數與長度"))
            or (sh.has_table and abs(sh.left / EMU - 5.6) < 0.05))
text(s, 5.6, 2.65, 3.6, 0.3, [("27 集的概況", {"bold": True, "size": 12, "color": DARK})])
table(s, 5.6, 3.0, 3.6, [
    ["項目", "最少～最多", "中位數"],
    ["音檔時長", "1.2～4.3 小時", "2.9 小時"],
    ["每集計分題數", "1～5 題", "3 題"],
    ["參考稿字數", "1.1～4.4 萬詞", "2.9 萬詞"],
    ["標準答案長度", "1～82 詞", "5.5 詞"],
], col_w=[1.25, 1.35, 1.0], row_h=0.29, size=10, head_size=10, left_cols=(0,), bold_cols=(0,))
text(s, 5.6, 4.5, 3.6, 0.5, [("時長分布：1–2 小時 3 集、2–3 小時 12 集、3–4 小時 11 集、4 小時以上 1 集", {"size": 9, "color": MUTED})])
s.notes_slide.notes_text_frame.text += "\n右邊是 27 集的概況：音檔最短 1.2 小時、最長 4.3 小時，中位數 2.9 小時；每集計分的題數從 1 題到 5 題。標準答案很短，中位數只有 5.5 個詞，多半是一句話。"

# ---- 22: rule 1 with baseline, the full frozen rule
s = sl(22)
drop_shapes(s, lambda sh: sh.has_table or (sh.has_text_frame and sh.text_frame.text.startswith("規則：")))
table(s, 0.8, 1.3, 8.4, [
    ["版本", "WER", "專有名詞（不重複）", "專有名詞（次數）", "占全部次數", "答案關鍵詞", "規則 1"],
    ["baseline", "15.427%", "10,258 / 11,276", "37,806 / 40,604", "93.1%", "130", "基準"],
    ["prompt", "15.424%", "+25", "+130", "+0.32%", "±0", "通過"],
    ["llm", "15.428%", "+24", "+102", "+0.25%", "+1", "通過"],
    ["prompt_llm", "15.442%", "+38", "+189", "+0.47%", "±0", "通過"],
    ["adcut", "15.596%", ("−150", RED), ("−478", RED), "−1.18%", "±0", ("未通過", RED)],
], col_w=[1.2, 0.95, 1.55, 1.55, 1.05, 1.0, 1.1], row_h=0.3, size=10, head_size=10, left_cols=(0,), bold_cols=(0,), highlight=(1,))
text(s, 0.8, 3.25, 8.4, 1.8, [
    ([("規則（看結果前凍結）：", {"bold": True}), ("WER 降 ≥ 0.3 個百分點，或專有名詞（不重複）多對 ≥ 2 個；而且沒有變差：WER 上升 < 0.2 個百分點、專有名詞少對 ≤ 1 個、答案關鍵詞少對 0 個", {})], {"bullet": True}),
    ("prompt_llm 的 WER 比 baseline 高 0.015 個百分點、llm 高 0.001 個百分點，都在 0.2 的容許範圍內，所以通過", {"bullet": True}),
    ("ASR 的改善都很小：最多的 prompt_llm 也只改對 0.47% 的專有名詞出現次數，答案關鍵詞幾乎沒變", {"bullet": True}),
    ("adcut 沒過是預期中的：參考稿裡也有同樣的廣告口播，刪掉就被算成少對；它的目的是看檢索", {"bullet": True}),
], size=11, gap=5)
s.notes_slide.notes_text_frame.text = """規則 1 看 ASR 指標，第一列是 baseline 的原始數字，下面是各變體和 baseline 的差。
規則是看結果前凍結的：WER 降 0.3 個百分點以上，或專有名詞多拼對 2 個以上；而且不能變差，WER 上升要小於 0.2 個百分點、專有名詞少對不超過 1 個、答案關鍵詞不能少。
prompt_llm 的 WER 比 baseline 高 0.015 個百分點，llm 高 0.001 個百分點，都在 0.2 的容許範圍內，所以前三個都通過。但改善很小：最多的 prompt_llm 也只多拼對 189 次，占全部專有名詞出現次數的 0.47%，答案關鍵詞幾乎沒變。
adcut 沒通過是預期中的，因為參考稿本身也含有同樣的廣告口播，刪掉就被算成少對。它的目的是看檢索會不會變好，所以還是跑了 RAG，但不進入成對比較。"""

# ---- new: refusals of baseline and the four variants
ref = new_slide("ASR_opt 的拒答：baseline 與四個變體")
text(ref, 0.8, 1.22, 8.4, 0.3, [("qwen 找不到答案時，照提示詞回固定句「The answer cannot be found in the documents.」", {"size": 11, "color": MUTED})])
table(ref, 0.8, 1.55, 8.4, [
    ["版本", "拒答", "檢索沒找到答案", "答案在前 5 個 chunk 裡，qwen 仍拒答"],
    ["baseline", "7", "5：q06、q28、q34、q40、q80", "2：q43、q49"],
    ["prompt", "6", "3：q28、q43、q80", "3：q10、q14、q34"],
    ["llm", "7", "5：q06、q28、q34、q40、q80", "2：q43、q49"],
    ["prompt_llm", "4", "3：q08、q28、q80", "1：q34"],
    ["adcut", "9", "7：q06、q11、q18、q28、q40、q43、q80", "2：q14、q75"],
], col_w=[1.2, 0.6, 3.6, 3.0], row_h=0.3, size=10, head_size=10, left_cols=(0, 2, 3), bold_cols=(0,), highlight=(1,))
for x, h, body in [
    (0.8, "1  檢索沒找到答案（多數）", [
        ("q28、q80 五個版本都沒找到：檢索的問題，留給 retrieval_opt", {"bullet": True}),
        ("逐字稿一點小改動，答案 chunk 就擠進或掉出前 5 名：prompt 救回 q06、q40，卻弄丟 q43", {"bullet": True}),
    ]),
    (5.1, "2  答案在 chunk 裡，qwen 太保守", [
        ("q49：chunk 寫「40% of the voting power」，題目問「持股」→ 拒答", {"bullet": True}),
        ("q43：chunk 有「the crazy 5% rent charge」，沒連到「租金占營收比」", {"bullet": True}),
    ]),
]:
    box(ref, x, 3.45, 4.1, 1.35, fill=ROW_ALT)
    text(ref, x + 0.12, 3.5, 3.9, 0.3, [(h, {"bold": True, "size": 12, "color": DARK})])
    text(ref, x + 0.12, 3.82, 3.9, 0.95, body, size=10, gap=2)
footnote(ref, "拒答題照常計分，不跳過；拒答的事實分數以 0 計（見補充頁「拒答的評分修正」）。")
notes(ref, """這頁是 baseline 和四個變體的拒答。qwen 找不到答案時，提示詞規定它回一句固定的話，所以拒答可以準確數出來。
拒答的原因分兩類。第一類是檢索沒找到答案，占多數。q28、q80 在五個版本都沒找到，這是檢索的問題，留給 retrieval_opt 處理。另外，逐字稿一點小改動，答案所在的 chunk 就可能擠進或掉出前 5 名，例如 prompt 救回了 q06、q40，卻弄丟了 q43；adcut 的拒答最多，有 7 題是檢索沒找到。
第二類是答案其實在 chunk 裡，但 qwen 太保守。例如 q49，chunk 寫的是 40% 的投票權，題目問持股，qwen 認為兩者不同就拒答；q43 的 chunk 有 5% 的租金，但沒直接寫租金占營收比。
拒答題照常計分，不跳過；拒答的事實分數以 0 計。""")

# ---- new: scores of the five versions with the three-group cross-validation
sc = new_slide("ASR_opt：各版本的分數")
text(sc, 0.8, 1.22, 8.4, 0.3, [("上排是 70 題平均；下排小字是交叉驗證 3 組各自的平均（第 1 / 2 / 3 組，%）；綠色為該欄最好", {"size": 11, "color": MUTED})])
G = lambda v, g: f"{v}%\n{g}"
table(sc, 0.8, 1.58, 8.4, [
    ["版本", "Context Recall", "Context Precision", "Faithfulness", "Answer Correctness", "拒答"],
    ["baseline", (G(81.7, "71.5 / 91.3 / 82.6"), GREEN), G(64.6, "61.6 / 74.6 / 57.7"), G(81.2, "85.1 / 81.7 / 76.3"), G(59.0, "51.0 / 71.9 / 54.6"), "7"],
    ["prompt", G(80.6, "80.9 / 82.6 / 78.3"), G(62.8, "60.5 / 67.8 / 60.3"), G(81.1, "85.1 / 86.6 / 70.6"), (G(61.1, "52.7 / 70.1 / 60.8"), GREEN), "6"],
    ["llm", G(81.0, "69.4 / 91.3 / 82.6"), G(64.1, "67.0 / 62.0 / 63.1"), G(84.3, "94.9 / 89.1 / 67.7"), G(56.3, "51.2 / 70.8 / 47.3"), "7"],
    ["prompt_llm", G(76.7, "69.4 / 87.0 / 73.9"), G(59.2, "58.4 / 61.7 / 57.6"), (G(84.7, "88.5 / 97.2 / 66.7"), GREEN), G(57.5, "49.6 / 66.0 / 57.1"), ("4", GREEN)],
    ["adcut", G(78.3, "77.8 / 85.5 / 71.7"), (G(65.4, "67.3 / 78.4 / 50.5"), GREEN), G(79.6, "91.3 / 82.0 / 65.0"), G(56.5, "49.8 / 65.3 / 54.6"), "9"],
], col_w=[1.4, 1.55, 1.55, 1.45, 1.6, 0.85], row_h=0.47, size=11, head_size=10, left_cols=(0,), bold_cols=(0,), highlight=(1,))
text(sc, 0.8, 4.5, 8.4, 0.6, [
    ("組和組的差距比版本之間大：baseline 的 CR 在三組是 71.5%～91.3%，版本之間的平均只差 5 個百分點以內", {"bullet": True}),
    ("沒有一個變體在三組都比 baseline 好；Faithfulness 不計拆不出陳述的拒答題（66–68 題）", {"bullet": True}),
], size=10, gap=3)
notes(sc, """這頁是 baseline 和四個變體的 RAGAS 分數。每格上面是 70 題的平均，下面的小字是交叉驗證：27 集事先分成 3 組，每組各算一次平均。
可以看到組和組之間的差距，比版本之間大很多。baseline 自己的 Context Recall 在三組就從 71.5% 跳到 91.3%，但版本之間的平均只差 5 個百分點以內。
每一欄最好的不是同一個版本：CR 最好的是 baseline，CP 是 adcut，AC 是 prompt，而且沒有一個變體在三組都比 baseline 好。平均差這麼小，要用下一頁的成對比較判斷是不是真的不同。""")

# ---- new: paired comparison with baseline (variants that passed rule 1)
pc = new_slide("ASR_opt：和 baseline 成對比較")
text(pc, 0.8, 1.22, 8.4, 0.3, [("和 baseline 的差（個百分點）；下排是 95% 信賴區間，整段 > 0 或 < 0 才算顯著", {"size": 11, "color": MUTED})])
table(pc, 0.8, 1.58, 8.4, [
    ["版本", "Context Recall", "Context Precision", "Faithfulness", "Answer Correctness", "顯著？"],
    ["prompt", "−1.1\n[−8.9, +6.8]", "−1.8\n[−9.1, +5.5]", "−0.3\n[−9.1, +8.4]", "+2.1\n[−5.1, +9.2]", "無"],
    ["llm", "−0.7\n[−2.1, +0.0]", "−0.5\n[−6.4, +5.4]", "+3.4\n[−3.1, +10.4]", "−2.7\n[−7.2, +1.1]", "無"],
    ["prompt_llm", "−5.0\n[−14.3, +3.6]", "−5.4\n[−13.4, +2.8]", "+4.8\n[−4.4, +14.6]", "−1.6\n[−10.3, +7.0]", "無"],
], col_w=[1.4, 1.5, 1.5, 1.4, 1.6, 1.0], row_h=0.55, size=11, head_size=10, left_cols=(0,), bold_cols=(0,))
text(pc, 0.8, 3.9, 8.4, 1.15, [
    ("三個變體、四個指標的信賴區間都包含 0：和 baseline 分不出差別", {"bullet": True}),
    ("區間寬約 12–18 個百分點，只代表分不出差別，不代表比較好；llm 的 CR 上限剛好是 0，在邊界上但不算顯著變差", {"bullet": True}),
    ("adcut 沒通過規則 1，不做成對比較；Faithfulness 不計兩邊任一邊拆不出陳述的題（66–67 題）", {"bullet": True}),
], size=11, gap=4)
notes(pc, """這頁是通過規則 1 的三個變體，和 baseline 逐題成對比較的結果。每格上面是平均差，下面是 95% 信賴區間。
三個變體在四個指標上的信賴區間全部包含 0，也就是和 baseline 分不出差別。區間寬約 12 到 18 個百分點，代表 70 題的解析度有限，只能說分不出差別，不能說比較好。
llm 的 Context Recall 區間上限剛好是 0，在邊界上，但不算顯著變差。adcut 沒有通過 ASR 指標，所以不做成對比較。""")

# ---- 25: drop the keyword remark, explain the per-question check
s = sl(25)
drop_shapes(s, lambda sh: sh.top / EMU > 3.4 and not sh.is_placeholder)
box(s, 0.8, 3.3, 5.1, 1.75, fill=ROW_ALT)
text(s, 0.92, 3.34, 4.9, 0.3, [("怎麼判斷是洗牌還是真效果（逐題比對）", {"bold": True, "size": 12, "color": DARK})])
text(s, 0.92, 3.66, 4.9, 1.38, [
    ("挑出 CR 有變化的題：4 個變體合計 34 題次", {"bullet": True}),
    ("取 CR 較高那一邊檢索到的 5 個 chunk，答案的依據就在裡面", {"bullet": True}),
    ("去掉標點和大小寫，檢查這些文字在 CR 較低那一邊的逐字稿裡是否一字不差還在", {"bullet": True}),
    ("還在、或只差口頭語和拼法 → 答案沒被改，分數變化只能來自切點移動（洗牌）；改到答案 → 真效果", {"bullet": True}),
], size=10, gap=2)
for i, (v, lab, c) in enumerate([("29", "題次是洗牌", DARK), ("4", "題次是真效果", RED), ("1", "題次待定", MUTED)]):
    stat(s, 6.05 + i * 1.07, 3.35, 1.0, v, lab, color=c, vsize=26)
text(s, 6.05, 4.5, 3.2, 0.55, [("1000 字元切段對任何改動都很敏感，雜訊蓋過 ASR 的效果", {"size": 10, "bold": True, "color": DARK})])
s.notes_slide.notes_text_frame.text = """這是 ASR_opt 最重要的發現。q08 的答案句在每份逐字稿裡一字不差，但 prompt_llm 前面有 125 處小改動，多數只是標點，讓答案句往後移了 170 個字元。chunk 每 1000 字元切一刀，切點跟著移動，答案被切成兩半，兩半都沒排進前 5 名。
為了確認這不是個案，我逐題比對：先挑出 Context Recall 有變化的題，四個變體合計 34 題次。取 CR 比較高那一邊檢索到的 5 個 chunk，答案的依據就在裡面；再檢查這些文字在 CR 比較低那一邊的逐字稿裡，是不是一字不差還在。如果還在，或只差口頭語和拼法，代表答案沒被改，分數變化只能是切點移動造成的洗牌；如果改到了答案，才算真效果。
結果 34 題次裡 29 題次是洗牌，只有 4 題次是真效果，1 題次待定。雜訊遠大於 ASR 的效果，這也是 retrieval_opt 要先處理切段的原因。"""

# ---- 26: cross-validation slide, retitled (moved after the RAGAS metrics below)
retitle(sl(26), "交叉驗證：依集數分 3 組")

# ---- 27: conclusion rebuilt from ASR metrics + paired comparison + cross-validation
s = sl(27)
retitle(s, "ASR_opt 的結論：保留 baseline")
clear_body(s)
table(s, 0.8, 1.32, 8.4, [
    ["變體", "ASR 指標（規則 1）", "和 baseline 成對比較", "交叉驗證：CR 三組的差", "交叉驗證：AC 三組的差"],
    ["prompt", "通過；多對 0.32% 的專有名詞", "4 個指標都不顯著", "+9.4 / −8.7 / −4.3", "+1.7 / −1.7 / +6.2"],
    ["llm", "通過；多對 0.25% 的專有名詞", "4 個指標都不顯著", "−2.1 / 0.0 / 0.0", "+0.2 / −1.1 / −7.3"],
    ["prompt_llm", "通過；多對 0.47% 的專有名詞", "4 個指標都不顯著", "−2.1 / −4.3 / −8.7", "−1.4 / −5.9 / +2.6"],
], col_w=[1.2, 2.2, 1.7, 1.65, 1.65], row_h=0.4, size=10, head_size=10, left_cols=(0, 1, 2), bold_cols=(0,))
box(s, 0.8, 3.1, 8.4, 1.6, fill=ROW_ALT)
text(s, 0.95, 3.15, 8.1, 0.3, [("選 baseline 的理由", {"bold": True, "size": 12, "color": DARK})])
text(s, 0.95, 3.48, 8.1, 1.55, [
    ([("ASR 指標：", {"bold": True}), ("改善都在專有名詞出現次數的 0.5% 以內，答案關鍵詞幾乎沒變，碰不到答案", {})], {"bullet": True}),
    ([("成對比較：", {"bold": True}), ("三個變體在 CR、CP、Faithfulness、AC 都和 baseline 分不出差別", {})], {"bullet": True}),
    ([("交叉驗證：", {"bold": True}), ("三組的差正負不一，和切點洗牌的雜訊一致；只有 prompt_llm 的 CR 三組都是負的", {})], {"bullet": True}),
    ([("成本：", {"bold": True}), ("baseline 最簡單，產品不需要集名，也不必多跑一次 qwen", {})], {"bullet": True}),
], size=11, gap=4)
s.notes_slide.notes_text_frame.text = """ASR_opt 的結論是保留 baseline。adcut 沒通過 ASR 指標，這裡只看通過的三個變體，用三種證據判斷。
第一是 ASR 指標：改善都在專有名詞出現次數的 0.5% 以內，答案關鍵詞幾乎沒變，碰不到答案。
第二是成對比較：三個變體在四個指標上都和 baseline 分不出差別。
第三是交叉驗證：三組的差正負不一，例如 prompt 的 CR 是 +9.4、−8.7、−4.3，和切點洗牌的雜訊一致；唯一三組同方向的是 prompt_llm 的 CR，而且是變差。
既然沒有變體有可測得的好處，就選最簡單的 baseline：產品不需要集名，也不必多跑一次 qwen。"""

# ---- 28: say the numbers come from baseline; spell out "squeezed out by other episodes"
s = sl(28)
footnote(s, "以上數字都是觀察 baseline 的 70 題得到的。")
for sh in s.shapes:
    if sh.has_text_frame and sh.text_frame.text.strip() == "~5":
        set_cell(sh, "~5 / 15")
    if sh.has_text_frame and sh.text_frame.text.strip() == "題真的被別集擠掉":
        set_cell(sh, "CR 未滿分的題：前 5 名多來自別集，例如 q80 被 Nintendo 那集佔走")
        for r in sh.text_frame.paragraphs[0].runs:
            r.font.size = Pt(10)
s.notes_slide.notes_text_frame.text = """進入 retrieval_opt 前，我先觀察 baseline 的 70 題，找出檢索的問題。
第一個問題是切段很粗糙：前 5 名的 350 個 chunk 只有 22 個剛好結束在句尾，這也是切點洗牌的根源。
第二個問題是找對集、但找錯段：CR 沒拿滿分的 15 題裡，有 8 題的前 5 名大多來自正確的那一集，只是沒有含答案的那一段。反過來，前 5 名大多來自別的集數、真正被別集擠掉的只有大約 5 題，例如 q80 問 Trip Hawkins 最喜歡的遊戲，前 5 名被 Nintendo 那集佔走。所以主要要解決的是同一集裡找錯段。"""

# ---- 29: rejected ideas as a list
s = sl(29)
drop_shapes(s, lambda sh: sh.has_text_frame and sh.text_frame.text.startswith("刷掉的點子"))
text(s, 0.8, 3.95, 8.4, 1.15, [
    ("刷掉的點子", {"bold": True, "size": 11, "color": DARK}),
    ("完整版 Contextual Retrieval：每個 chunk 叫一次 qwen，每集多約 9 分鐘", {"bullet": True}),
    ("HyDE／query 改寫：提問時間約兩倍", {"bullet": True}),
    ("Metadata Pre-filtering：38 題得先猜是哪一集，猜錯就救不回", {"bullet": True}),
    ("MMR 去重：可能刪掉同集的相關段落", {"bullet": True}),
], size=10, gap=1)

# ---- 32: V4 vs V1 describes what is added on top of V1
s = sl(32)
t = next(sh for sh in s.shapes if sh.has_table).table
row = next(r for r in t.rows if r.cells[0].text_frame.text.strip() == "V4 vs V1")
set_cell(row.cells[1], "V1 上加 reranker 和摘要")

# ---- 33: green for the best CR and AC; why only CP gets its three groups
s = sl(33)
t = next(sh for sh in s.shapes if sh.has_table).table
hdr = [c.text_frame.text.strip() for c in t.rows[0].cells]
for col in ("Context Recall", "Answer Correctness"):
    ci = hdr.index(col)
    cells = [r.cells[ci] for r in list(t.rows)[1:]]
    best = max(cells, key=lambda c: float(c.text_frame.paragraphs[0].text.split()[0].replace("−", "-")))
    for r in best.text_frame.paragraphs[0].runs:
        r.font.color.rgb = GREEN
        r.font.bold = True
drop_shapes(s, lambda sh: sh.has_text_frame and sh.text_frame.text.startswith("V4 的 CP +14.5"))
text(s, 0.8, 4.05, 8.4, 1.05, [
    ("V4 的 CP +14.5：唯一信賴區間整段大於 0，三組都進步 → 在不同集數上都穩定", {"bullet": True}),
    ("累積效果：V1 +4.6、reranker +2.9、摘要 +7.0，每步都小於約 ±9 的偵測門檻，加起來才看得出來", {"bullet": True}),
    ("只列 CP 的三組：交叉驗證用來確認顯著的效果穩不穩；CR、AC 沒有版本顯著，Faithfulness 只報告、不當選擇依據", {"bullet": True}),
], size=10, gap=3)
text(s, 0.8, 5.12, 6.6, 0.3, [("粗體綠字：CR、AC 欄的最高值（都不顯著）；黃底：唯一顯著進步的 V4", {"size": 10, "color": MUTED})])
s.notes_slide.notes_text_frame.text += "\n右邊只列 CP 的三組，因為交叉驗證是用來確認一個顯著的效果在不同集數上穩不穩。CR 和 AC 沒有任何版本顯著進步，Faithfulness 只報告、不當選擇依據，所以只看 CP。綠色是 CR 和 AC 欄的最高值：CR 是 V2，AC 是 V4，但都不顯著。"

# ---- 34: the 2x2 check, rebuilt with the two factors spelled out (moved to the appendix)
s = sl(34)
clear_body(s)
text(s, 0.8, 1.22, 8.4, 0.5, [
    ([("檢索分兩步：", {"bold": True}), ("① 混合檢索從索引取前 20 個候選 → ② reranker 讀候選的文字重排，留前 5 個。", {})], {}),
    ("摘要可以在 ① 影響誰進前 20（摘要寫進索引），也可以在 ② 影響排序（reranker 讀到摘要）。", {}),
], size=11, gap=2)
table(s, 0.8, 1.85, 8.4, [
    ["條件", "① 候選從哪個索引取", "② reranker 讀到的文字", "CR", "CP"],
    ["C1（V2 的選法）", "V2 索引：集名 + chunk", "集名 + chunk", "89.8%", "72.9%"],
    ["C2", "V2 索引：集名 + chunk", "集名 + 摘要 + chunk", "88.1%", "77.4%"],
    ["C3", "V4 索引：集名 + 摘要 + chunk", "集名 + chunk", "86.0%", "76.4%"],
    ["C4（V4 的選法）", "V4 索引：集名 + 摘要 + chunk", "集名 + 摘要 + chunk", "87.4%", "77.4%"],
], col_w=[1.55, 2.6, 2.25, 1.0, 1.0], row_h=0.32, size=10, head_size=10, left_cols=(0, 1, 2), bold_cols=(0,))
text(s, 0.8, 3.55, 8.4, 1.5, [
    ("假設「摘要要讓 reranker 讀到才有用」沒有被證實：", {"bold": True, "size": 11, "color": DARK}),
    ("C2（只在 ② 用摘要）和 C3（只在 ① 用摘要）的 CP 都比 C1 多約 4 個百分點；兩者都用（C4）也只多 4.6，不能相加；全部不顯著", {"bullet": True}),
    ("V4 比 V2 多的 CP 7.0 ≈ 選到不同 chunk 4.6 + judge 看到摘要 1.6 + 執行間變動 0.8", {"bullet": True}),
    ("只重跑檢索、只評 CR 和 CP，給 judge 的 context 都不放摘要；C1、C4 和實際 V2、V4 有 62、66 / 70 題選到相同的 chunk", {"bullet": True}),
], size=10, gap=3)
s.notes_slide.notes_text_frame.text = """這頁驗證摘要是不是要配上 reranker 才有用。動機是：摘要單獨加在 V1 上 CP 只多 1.4，加在 reranker 上卻多 7.0。
檢索分兩步：第一步混合檢索從索引取前 20 個候選，第二步 reranker 讀這些候選的文字重新排序，留前 5 個。摘要可以在兩個地方起作用：第一步，摘要寫進索引，影響誰能進前 20；第二步，reranker 讀到摘要，影響排序。
所以做了 2 乘 2 的四個條件。C1 是 V2 的選法：用沒有摘要的 V2 索引取候選，reranker 只讀集名加 chunk。C2 一樣用 V2 索引取候選，但 rerank 時把摘要接在 chunk 前面給 reranker 讀。C3 反過來，用有摘要的 V4 索引取候選，但 reranker 只讀集名加 chunk。C4 兩步都用摘要，就是 V4 的選法。
結果假設沒有被證實：只在第二步或只在第一步用摘要，CP 都多約 4 個百分點，兩步都用也只多 4.6，而且全部不顯著。V4 比 V2 多的 7 個百分點，大約可以拆成選到不同 chunk、judge 看到摘要文字、和執行之間的小變動三塊。"""

# ---- 36: retrieval_opt conclusion
s = sl(36)
retitle(s, "retrieval_opt 結論：選擇 V4")
clear_body(s)
for i, (h, sym, body) in enumerate([
    ("V4 用到的優化", "V4", [
        ("① 句子邊界切段（400 字元）", {"bullet": True}),
        ("② chunk 開頭加集名", {"bullet": True}),
        ("③ 每集摘要加在 chunk 開頭", {"bullet": True}),
        ("④ reranker：取 20 名重排留 5 名", {"bullet": True}),
        ("⑤ 前後段視窗各 1 段", {"bullet": True}),
    ]),
    ("選擇的原因", "✓", [
        ("Context Precision 顯著進步：64.6% → 79.0%（+14.5 個百分點）", {"bullet": True}),
        ("交叉驗證三組都進步：+12.8 / +5.7 / +25.0", {"bullet": True}),
        ("拒答減少：7 → 3 題", {"bullet": True}),
        ("Faithfulness、AC 平均也最高", {"bullet": True}),
    ]),
    ("付出的代價", "$", [
        ("上傳：每集十幾次 qwen 呼叫產生摘要", {"bullet": True}),
        ("提問：reranker 在 CPU 上每題多約 1.3 秒", {"bullet": True}),
        ("CR 沒有顯著進步（+4.3，區間跨過 0）", {"bullet": True}),
    ]),
]):
    x = 0.8 + i * 2.85
    box(s, x, 1.35, 2.7, 3.65, fill=ROW_ALT if i != 1 else YELLOW_SOFT)
    badge(s, x + 0.12, 1.47, sym, d=0.36, size=10 if len(sym) > 1 else 13)
    text(s, x + 0.55, 1.45, 2.1, 0.4, [(h, {"bold": True, "size": 13, "color": DARK})], anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.12, 2.0, 2.5, 2.95, body, size=11, gap=6)
s.notes_slide.notes_text_frame.text = """retrieval_opt 最後選 V4。V4 用到了全部五個優化：句子邊界切段、chunk 開頭加集名、每集摘要、reranker，以及前後段視窗。
選它的原因有三個：第一，Context Precision 從 64.6% 進步到 79.0%，多 14.5 個百分點，是唯一相對 baseline 顯著進步的版本；第二，交叉驗證的三組都進步，代表效果在不同集數上都穩定；第三，拒答從 7 題降到 3 題。Faithfulness 和 Answer Correctness 的平均也最高。
代價是上傳時每集多十幾次 qwen 呼叫產生摘要，提問時 reranker 每題多約 1.3 秒。要誠實說的是 Context Recall 沒有顯著進步。"""

# ---- new: questions asked during an upload (appendix, after the live-test slide)
ct = new_slide("系統實測：上傳期間提問的延遲")
text(ct, 0.8, 1.22, 8.4, 0.3, [("FTX 那集照產品流程跑：先轉錄，再用 qwen 寫摘要；期間透過 web 的 /rag/ask 提問，共 4 次測試", {"size": 11, "color": MUTED})])
label(ct, 0.8, 1.65, "1", "轉錄到一半時提問", w=3.6)
table(ct, 0.8, 2.02, 4.1, [
    ["情境", "回應時間"],
    ["平常（qwen 要先載入）", "5.8 秒"],
    ["轉錄中（第 4 次，完整流程）", ("33.3 秒（5.7 倍）", RED)],
    ["轉錄中（第 2 次）", "6.2 秒"],
], col_w=[2.6, 1.5], row_h=0.34, size=10, head_size=10, left_cols=(0,), bold_cols=(0,))
text(ct, 0.8, 3.42, 4.1, 0.3, [("同樣的情境差 5 倍：結果不穩定", {"size": 10, "color": MUTED})])
label(ct, 5.1, 1.65, "2", "轉錄完接著寫摘要，摘要期間提問", w=3.7)
table(ct, 5.1, 2.02, 4.1, [
    ["情境", "回應時間"],
    ["平常（qwen 已在顯存）", "3.3 秒"],
    ["摘要中（第 4 次）", ("24.1 秒（7.3 倍）", RED)],
    ["摘要中（第 3 次，真實順序）", "31.1–32.6 秒"],
], col_w=[2.6, 1.5], row_h=0.34, size=10, head_size=10, left_cols=(0,), bold_cols=(0,))
text(ct, 5.1, 3.42, 4.1, 0.3, [("要先等目前那次摘要呼叫（20–40 秒）結束", {"size": 10, "color": MUTED})])
box(ct, 0.8, 3.85, 8.4, 1.2, fill=ROW_ALT)
text(ct, 0.92, 3.9, 8.2, 1.12, [
    ([("沒有 OOM，但會變慢：", {"bold": True}), ("轉錄或摘要期間，專用顯存 7.9 GB 幾乎滿載，另有 1.6–2.0 GB 溢出到共享 GPU 記憶體（系統 RAM）", {})], {"bullet": True}),
    ([("誰的機制：", {"bold": True}), ("Windows WDDM 的共享 GPU 記憶體，加上 NVIDIA 驅動的「CUDA 系統記憶體備援」；Ollama 仍回報 qwen 100% 在 GPU", {})], {"bullet": True}),
    ([("安全措施：", {"bold": True}), ("監看程式偵測到 OOM 或 CUDA 錯誤就停掉測試容器；4 次都沒有觸發", {})], {"bullet": True}),
], size=10, gap=3)
notes(ct, """這頁是上傳和提問同時發生時的實測。用 FTX 那集照產品的流程跑：先用 turbo 轉錄，再用 qwen 寫摘要，期間透過 web 的 API 提問，共做了 4 次。
第一種情況是轉錄到一半時提問。平常 qwen 要先載入時是 5.8 秒；第 4 次完整流程時要 33.3 秒，慢了 5.7 倍；但第 2 次同樣的情境只要 6.2 秒，差了 5 倍，結果不穩定。
第二種情況是轉錄完接著寫摘要，摘要期間提問。平常 qwen 已在顯存時是 3.3 秒；摘要中要 24 到 33 秒，慢了約 7 倍。原因之一是 Ollama 一次只處理一個請求，提問要先等目前那次摘要呼叫結束。
變慢的原因是專用顯存 7.9 GB 幾乎滿了，另外 1.6 到 2.0 GB 溢出到共享 GPU 記憶體，也就是系統 RAM。這是 Windows WDDM 和 NVIDIA 驅動的系統記憶體備援機制，不會 OOM，但會變慢；Ollama 看不到這件事，仍回報 qwen 100% 在 GPU。4 次測試都沒有 OOM。""")

# ---- 54: overview of the vLLM inference project (from its README), not the speech-RAG project
s = sl(54)
assert any(sh.has_text_frame and sh.text_frame.text.startswith("使用 Colab T4 GPU") for sh in s.shapes)
drop_shapes(s, lambda sh: sh.top / EMU > 1.6 and not sh.is_placeholder)
text(s, 0.8, 1.6, 8.4, 0.3, [("模型 Qwen2.5-3B-Instruct（AWQ 版：Qwen2.5-3B-Instruct-AWQ）；vLLM 0.6+；顯存固定預留 85%（約 12 GB）", {"size": 11, "color": MUTED})])
for i, (head, body) in enumerate([
    ("AWQ 4-bit 權重量化", [
        ("權重顯存 6.33 → 1.82 GB（−71.2%）", {"bullet": True}),
        ("空出的顯存給 KV cache：5.73 → 10.26 GB（+79.1%）", {"bullet": True}),
        ("30 個併發請求：330.54 TPS，原本 279.65（+18.2%）", {"bullet": True}),
    ]),
    ("Chunked Prefill", [
        ("長 prompt 每 2,048 token 切一段 prefill，和 decode 交錯", {"bullet": True}),
        ("16K prompt：ITL 231.45 → 224.42 ms（−3.0%），總延遲少 7.2 秒", {"bullet": True}),
        ("8K 反而略慢（ITL 69.70 → 71.47 ms）", {"bullet": True}),
    ]),
    ("Automatic Prefix Caching", [
        ("共用前綴（system prompt、RAG context）的 KV cache 直接重用", {"bullet": True}),
        ("平均 TTFT 7,388.60 → 827.25 ms（−88.8%）", {"bullet": True}),
        ("P99 TTFT −78.9%；快取命中率 76.03%", {"bullet": True}),
    ]),
]):
    x = 0.8 + i * 2.85
    box(s, x, 2.0, 2.7, 2.95, fill=YELLOW_SOFT if i == 2 else WHITE)
    badge(s, x + 0.15, 2.14, str(i + 1))
    text(s, x + 0.6, 2.1, 2.05, 0.42, [(head, {"bold": True, "size": 12, "color": DARK})], anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.15, 2.65, 2.45, 2.25, body, size=11, gap=5)
s.notes_slide.notes_text_frame.text = """這是第二個個人專案：用 vLLM 做 LLM 推論的效能優化，三天各測一種技術。模型是 Qwen2.5-3B-Instruct，顯存固定預留 85%，大約 12 GB。
第一天是 AWQ 4-bit 權重量化。權重從 6.33 GB 降到 1.82 GB，少了 71%；省下的顯存讓 KV cache 從 5.73 GB 變成 10.26 GB，所以 30 個併發請求時，吞吐量從每秒 279.65 個 token 提升到 330.54，多了 18%。
第二天是 Chunked Prefill，把長 prompt 每 2048 個 token 切一段做 prefill，和 decode 交錯執行。16K 的 prompt 每個 token 的間隔少 3%，總延遲少約 7 秒；但 8K 反而略慢，所以效果不大。
第三天是 Automatic Prefix Caching。多個請求共用同一段前綴時，例如 system prompt 或 RAG 的 context，直接重用前綴的 KV cache。平均的首字延遲從 7.4 秒降到 0.83 秒，少了 89%，快取命中率 76%。這是三個技術裡效果最大的。"""

# ======== review round 3
# ---- 4: results list ASR_opt first, then retrieval_opt
s = sl(4)
drop_shapes(s, lambda sh: sh.has_text_frame and sh.text_frame.text.startswith("retrieval_opt = V4"))
text(s, 6.65, 2.6, 2.45, 2.3, [
    ("ASR_opt", {"bold": True, "size": 12, "color": DARK}),
    ("逐字稿優化測不到好處 → 保留 baseline", {"size": 11}),
    ("retrieval_opt = V4", {"bold": True, "size": 12, "color": DARK}),
    ([("Context Precision ", {}), ("64.6% → 79.0%", {"bold": True})], {}),
    ("+14.5 個百分點，唯一顯著的進步", {"size": 10, "color": MUTED}),
    ([("拒答 ", {}), ("7 → 3 題", {"bold": True})], {}),
], size=11, gap=4)
s.notes_slide.notes_text_frame.text = """專案分三個面向。左邊是系統：前後端、背景轉錄、檢索和本機的 LLM。
中間是評估：用 Acquired podcast 的 27 集和 70 題問答，ASR 看錯字率和專有名詞，RAG 用 RAGAS 的四個指標，每個比較都用成對 bootstrap 判斷是不是真的進步。
右邊是成果，依優化的順序：先做 ASR 逐字稿的優化，測不到好處，所以保留 baseline；再做檢索的優化，選出 V4，Context Precision 從 64.6% 提升到 79.0%，是唯一統計上顯著的進步，拒答也從 7 題降到 3 題。"""

# ---- 8: the flow shows the strategies only, not which version won
s = sl(8)
for sh in s.shapes:
    if sh.has_text_frame:
        for p in list(sh.text_frame.paragraphs):
            if p.text.strip().startswith("→ 結果"):
                p._p.getparent().remove(p._p)
s.notes_slide.notes_text_frame.text = """評估分層進行，每一層只改一個環節，起點是上一層選出來的版本，這樣才知道進步是哪個改動帶來的。
baseline 是產品原本的管線；ASR_opt 改逐字稿，試了轉錄提示、LLM 校正和刪廣告；retrieval_opt 改切段和檢索，試了句子切段、集名、摘要、reranker 和前後段視窗。每一層選出哪個版本，後面會依評估結果說明。"""

# ---- 9: a heading for the exclusion table too
text(sl(9), 0.8, 3.3, 4.6, 0.3, [("QA：排除 10 題的原因", {"bold": True, "size": 12, "color": DARK})])

# ---- 17: mark what a person reviewed before freezing
t = next(sh for sh in sl(17).shapes if sh.has_table).table
for row in list(t.rows)[1:]:
    name = row.cells[0].text_frame.text.strip()
    if name == "WER":
        set_cell(row.cells[1], "字詞錯誤率。先正規化：小寫、去標點、去口頭語；扣掉廣告、片頭片尾區段（人工審閱後凍結）")
    if name == "答案關鍵詞召回":
        set_cell(row.cells[1], "80 題標準答案的 156 個關鍵詞（LLM 起草、人工審閱後凍結），ASR 稿裡有沒有出現")
sl(17).notes_slide.notes_text_frame.text += "\n有兩樣東西是人工審閱後才凍結的：WER 要扣掉的廣告、片頭片尾區段，是程式先找出對不上的長區段，我逐段確認是廣告或片頭片尾；答案關鍵詞是 LLM 先從標準答案起草，我審過再凍結。"

# ---- 19: a worked example of the paired bootstrap; clearer episode-level wording
s = sl(19)
drop_shapes(s, lambda sh: sh.has_text_frame and sh.text_frame.text.startswith("每一題算「新版"))
text(s, 0.8, 1.35, 4.25, 1.6, [
    ("每一題算「新版 − 舊版」的差，同一題兩版比，題目難易互相抵銷", {"bullet": True}),
    ("從 70 個差值有放回地抽 70 個、算平均，重複 1 萬次；取中間 95% 當信賴區間", {"bullet": True}),
    ("整段 > 0 才算顯著進步，整段 < 0 才算顯著變差", {"bullet": True}),
    ("和 baseline 比時改成整集一起抽：同一集的題目共用同一份逐字稿和索引，會一起變動", {"bullet": True}),
], size=11, gap=3)
text(s, 0.8, 3.0, 4.25, 0.3, [("實際計算：每題 V2 − V1 的 CR", {"bold": True, "size": 11, "color": DARK})])
table(s, 0.8, 3.3, 4.25, [
    ["差值", "題數", "題目"],
    ["+100", "7", "q01、q28、q43、q46、q48、q60、q71"],
    ["+50", "1", "q11"],
    ["0", "60", "—"],
    ["−50 / −100", "1 / 1", "q13 / q02"],
], col_w=[0.95, 0.6, 2.7], row_h=0.25, size=9, head_size=9, left_cols=(2,), bold_cols=(0,))
text(s, 0.8, 4.6, 4.3, 0.5, [
    ("平均 = (7×100 + 50 − 50 − 100) ÷ 70 = +8.6", {"bold": True}),
    ("重抽 1 萬次排序：第 2.5% 是 +0.7、第 97.5% 是 +16.4", {}),
], size=10, gap=1)
s.notes_slide.notes_text_frame.text = """平均高一點不代表真的進步，所以每個比較都用成對 bootstrap。每一題算新版減舊版，從這 70 個差值有放回地重抽 70 個、算平均，重複 1 萬次，取中間 95% 當信賴區間；整段大於 0 才算顯著進步。
左下是實際計算。V2 對 V1 的 Context Recall，70 題裡 7 題進步 100 個百分點、1 題進步 50，60 題不變，2 題退步。平均是 600 除以 70，等於 +8.6。把重抽 1 萬次的平均排序，第 2.5% 是 +0.7、第 97.5% 是 +16.4，整段在 0 的右邊，所以顯著。
和 baseline 比的時候，改成整集一起抽。同一集的題目用的是同一份逐字稿和同一批 chunk，切點一動，這幾題會一起變好或一起變差，不是互相獨立的。逐題抽會把它們當成獨立，區間太窄；整集一起抽，區間比較寬，但比較誠實。
70 題的限制是只抓得到大約正負 9 個百分點以上的差距。"""

# ---- 21: how initial_prompt reaches Whisper
s = sl(21)
for sh in s.shapes:
    if sh.has_text_frame and sh.text_frame.text.startswith("轉錄時用 initial_prompt"):
        set_cell(sh, "把「集名 + 詞表前 60 個名字」當 initial_prompt：當成 Whisper 文字解碼器的前文，接在每個 30 秒片段的轉錄前面，讓產生的文字偏向這些拼法（上限 223 token）")
        for r in sh.text_frame.paragraphs[0].runs:
            r.font.size = Pt(10)
s.notes_slide.notes_text_frame.text = """ASR_opt 做了四個實驗。prompt：把集名和詞表前 60 個名字組成一段文字，當成 Whisper 的 initial_prompt，也就是 Whisper 文字解碼器的前文。解碼器產生逐字稿時本來就會參考前一段的文字，initial_prompt 就是放在那個位置；faster-whisper 的批次模式會把它接在每個 30 秒片段前面，所以產生的文字會偏向提示裡的拼法。提示最多 223 個 token。詳細的運作方式放在補充頁。
llm：轉錄後讓 qwen 參考詞表校正拼字，字數變太多就退回原文。
prompt_llm 是前兩個的組合。adcut 是刪廣告：贊助口播用規則切，其他宣傳交給 qwen 判斷。詞表只來自評估以外的 173 集，避免偷看答案。"""

# ---- rule 1 slide: keep only the "no worse" clause
s = sl(22)
for sh in s.shapes:
    if sh.has_text_frame and sh.text_frame.text.startswith("規則（看結果前凍結）"):
        p = sh.text_frame.paragraphs[0]
        p.runs[0].text = "規則（看結果前凍結）："
        p.runs[1].text = "沒有變差：WER 上升 < 0.2 個百分點、專有名詞少對 ≤ 1 個、答案關鍵詞少對 0 個"

# ---- paired comparison: adcut back as a reference row
for row_pc in [pc]:
    t = next(sh for sh in row_pc.shapes if sh.has_table)
    tx, ty = t.left / EMU, t.top / EMU
    t._element.getparent().remove(t._element)
table(pc, tx, ty, 8.4, [
    ["版本", "Context Recall", "Context Precision", "Faithfulness", "Answer Correctness", "顯著？"],
    ["prompt", "−1.1\n[−8.9, +6.8]", "−1.8\n[−9.1, +5.5]", "−0.3\n[−9.1, +8.4]", "+2.1\n[−5.1, +9.2]", "無"],
    ["llm", "−0.7\n[−2.1, +0.0]", "−0.5\n[−6.4, +5.4]", "+3.4\n[−3.1, +10.4]", "−2.7\n[−7.2, +1.1]", "無"],
    ["prompt_llm", "−5.0\n[−14.3, +3.6]", "−5.4\n[−13.4, +2.8]", "+4.8\n[−4.4, +14.6]", "−1.6\n[−10.3, +7.0]", "無"],
    ["adcut（沒過規則 1）", "−3.3\n[−10.7, +3.8]", "+0.9\n[−6.8, +8.5]", "−0.1\n[−10.3, +10.3]", "−2.6\n[−8.5, +3.1]", "無"],
], col_w=[1.6, 1.45, 1.45, 1.35, 1.6, 0.95], row_h=0.5, size=11, head_size=10, left_cols=(0,), bold_cols=(0,))
drop_shapes(pc, lambda sh: sh.has_text_frame and sh.text_frame.text.startswith("三個變體、四個指標"))
text(pc, 0.8, 4.2, 8.4, 0.9, [
    ("四個變體、四個指標的信賴區間都包含 0：和 baseline 分不出差別", {"bullet": True}),
    ("區間寬約 12–20 個百分點，只代表分不出差別，不代表比較好；llm 的 CR 上限剛好是 0，在邊界上但不算顯著變差", {"bullet": True}),
    ("adcut 沒通過規則 1，列出來只當參考；Faithfulness 不計兩邊任一邊拆不出陳述的題（66–67 題）", {"bullet": True}),
], size=10, gap=3)
pc.notes_slide.notes_text_frame.text = """這頁是四個變體和 baseline 逐題成對比較的結果。每格上面是平均差，下面是 95% 信賴區間。
四個變體在四個指標上的信賴區間全部包含 0，也就是和 baseline 分不出差別。區間寬約 12 到 20 個百分點，代表 70 題的解析度有限，只能說分不出差別，不能說比較好。
llm 的 Context Recall 區間上限剛好是 0，在邊界上，但不算顯著變差。adcut 沒有通過 ASR 指標，這裡列出來只當參考：它唯一平均上升的是 Context Precision，因為前 5 名裡的廣告 chunk 變少了，但幅度很小，也不顯著。"""

# ---- ASR_opt conclusion: adcut back
s = sl(27)
drop_shapes(s, lambda sh: sh.top / EMU > 1.2 and not sh.is_placeholder)
table(s, 0.8, 1.32, 8.4, [
    ["變體", "ASR 指標（規則 1）", "和 baseline 成對比較", "交叉驗證：CR 三組的差", "交叉驗證：AC 三組的差"],
    ["prompt", "通過；多對 0.32% 的專有名詞", "4 個指標都不顯著", "+9.4 / −8.7 / −4.3", "+1.7 / −1.7 / +6.2"],
    ["llm", "通過；多對 0.25% 的專有名詞", "4 個指標都不顯著", "−2.1 / 0.0 / 0.0", "+0.2 / −1.1 / −7.3"],
    ["prompt_llm", "通過；多對 0.47% 的專有名詞", "4 個指標都不顯著", "−2.1 / −4.3 / −8.7", "−1.4 / −5.9 / +2.6"],
    ["adcut", ("未通過；專有名詞少對 150 個", RED), "4 個指標都不顯著", "+6.2 / −5.8 / −10.9", "−1.2 / −6.6 / 0.0"],
], col_w=[1.2, 2.2, 1.7, 1.65, 1.65], row_h=0.36, size=10, head_size=10, left_cols=(0, 1, 2), bold_cols=(0,))
box(s, 0.8, 3.35, 8.4, 1.7, fill=ROW_ALT)
text(s, 0.95, 3.4, 8.1, 0.3, [("選 baseline 的理由", {"bold": True, "size": 12, "color": DARK})])
text(s, 0.95, 3.72, 8.1, 1.3, [
    ([("ASR 指標：", {"bold": True}), ("改善都在專有名詞出現次數的 0.5% 以內，答案關鍵詞幾乎沒變；adcut 連規則 1 都沒過", {})], {"bullet": True}),
    ([("成對比較：", {"bold": True}), ("四個變體在 CR、CP、Faithfulness、AC 都和 baseline 分不出差別", {})], {"bullet": True}),
    ([("交叉驗證：", {"bold": True}), ("三組的差正負不一，和切點洗牌的雜訊一致；只有 prompt_llm 的 CR 三組都是負的", {})], {"bullet": True}),
    ([("成本：", {"bold": True}), ("baseline 最簡單，產品不需要集名，也不必多跑一次 qwen", {})], {"bullet": True}),
], size=11, gap=3)
s.notes_slide.notes_text_frame.text = """ASR_opt 的結論是保留 baseline，用三種證據判斷。
第一是 ASR 指標：三個通過的變體改善都在專有名詞出現次數的 0.5% 以內，答案關鍵詞幾乎沒變，碰不到答案；adcut 連規則 1 都沒過，因為參考稿裡也有廣告，刪掉就被算成少對。
第二是成對比較：四個變體在四個指標上都和 baseline 分不出差別。
第三是交叉驗證：三組的差正負不一，例如 prompt 的 CR 是 +9.4、−8.7、−4.3，adcut 是 +6.2、−5.8、−10.9，和切點洗牌的雜訊一致；唯一三組同方向的是 prompt_llm 的 CR，而且是變差。
既然沒有變體有可測得的好處，就選最簡單的 baseline：產品不需要集名，也不必多跑一次 qwen。"""

# ---- 29: parent-child chunking among the rejected ideas
s = sl(29)
drop_shapes(s, lambda sh: sh.has_text_frame and sh.text_frame.text.startswith("刷掉的點子"))
text(s, 0.8, 3.92, 8.4, 1.2, [
    ("刷掉的點子", {"bold": True, "size": 11, "color": DARK}),
    ("完整版 Contextual Retrieval：每個 chunk 叫一次 qwen，每集多約 9 分鐘", {"bullet": True}),
    ("Parent-Child Chunking：小 chunk 檢索、回傳所屬的大段，要多維護一層父段；父段邊界固定，又回到切點問題。⑤ 前後段視窗零成本做到同樣的事", {"bullet": True}),
    ("HyDE／query 改寫：提問時間約兩倍", {"bullet": True}),
    ("Metadata Pre-filtering：38 題得先猜是哪一集，猜錯就救不回", {"bullet": True}),
    ("MMR 去重：可能刪掉同集的相關段落", {"bullet": True}),
], size=9.5, gap=0)
s.notes_slide.notes_text_frame.text += "\n刷掉的點子裡還有 Parent-Child Chunking：用小 chunk 檢索，再把它所屬的大段交給 LLM。它要多維護一層父段，而且父段的邊界是固定的，又會回到切點的問題。⑤ 前後段視窗是用命中的 chunk 往前後各帶一段，等於一個以命中位置為中心的動態父段，不用多建索引，所以選它。"

# ---- new appendix: how a text initial_prompt reaches Whisper
ip = new_slide("ASR_opt：initial prompt 怎麼用")
text(ip, 0.8, 1.22, 8.4, 0.3, [("initial prompt 是在轉錄當下放進文字解碼器的前文；不是接在音檔前面，也不是轉錄完才用", {"size": 11, "color": MUTED})])
for i, (h, body) in enumerate([
    ("Encoder：聽", [
        ("PyAV 先把 mp3／m4a／wav 解成 16 kHz 波形（音檔解碼，和 prompt 無關）", {"bullet": True}),
        ("轉成 log-mel 頻譜，每 30 秒輸出一串聲學特徵", {"bullet": True}),
    ]),
    ("Decoder：寫", [
        ("小型語言模型，一次產生一個文字 token", {"bullet": True}),
        ("每一步同時看：聲學特徵（聽到什麼）＋ 前面的文字（前文寫了什麼）", {"bullet": True}),
    ]),
]):
    y = 1.62 + i * 1.18
    box(ip, 0.8, y, 3.9, 1.08, fill=ROW_ALT)
    text(ip, 0.92, y + 0.05, 3.7, 0.3, [(h, {"bold": True, "size": 12, "color": DARK})])
    text(ip, 0.92, y + 0.36, 3.7, 0.7, body, size=10, gap=2)
box(ip, 4.9, 1.62, 4.3, 2.26, fill=WHITE)
text(ip, 5.02, 1.67, 4.1, 0.3, [("Decoder 看到的文字序列（示意）", {"bold": True, "size": 12, "color": DARK})])
text(ip, 5.02, 2.0, 4.1, 1.85, [
    ([("<|startofprev|>", {"bold": True, "color": MUTED})], {}),
    ([("Qualcomm. Irwin Jacobs, Andrew Viterbi, CDMA, …", {"bold": True, "color": RED})], {}),
    ("↑ initial prompt：假裝是上一段的逐字稿", {"size": 9, "color": MUTED}),
    ([("<|startoftranscript|><|en|><|transcribe|>", {"bold": True, "color": MUTED})], {}),
    ([("Today we're talking about Qual…", {"bold": True})], {}),
    ("↑ decoder 一個 token 一個 token 產生", {"size": 9, "color": MUTED}),
], size=10, gap=2)
box(ip, 0.8, 4.05, 8.4, 1.0, fill=YELLOW_SOFT)
text(ip, 0.92, 4.1, 8.2, 0.95, [
    ([("為什麼有用：", {"bold": True}), ("聽到像「維特比」的音，要在 Viterbi、Vitterbi、Witterby 之間選；前文出現過 Andrew Viterbi，語言模型就偏向這個拼法。發生在轉錄當下，是事前提示，不是事後校正（事後校正是 llm 變體）", {})], {"bullet": True}),
    ([("限制：", {"bold": True}), ("Whisper 本來就把上一段的結果當前文；批次模式每段獨立，所以提示接在每個 30 秒片段前。只會「偏向」，聲音差太多仍照聲音寫：專有名詞只多對約 0.3%", {})], {"bullet": True}),
], size=10, gap=3)
notes(ip, """這頁說明 initial prompt 這段文字到底怎麼用。
Whisper 分成兩半。Encoder 負責聽：mp3 或 m4a 先由 PyAV 解成 16 kHz 的波形，這才是音檔解碼，和 prompt 無關；再轉成 log-mel 頻譜，每 30 秒輸出一串聲學特徵。Decoder 負責寫：它本質上是一個小型語言模型，一次產生一個文字 token，每一步同時看兩樣東西，一是 encoder 的聲學特徵，也就是聽到什麼聲音，二是自己前面已經有的文字。
initial prompt 放在 decoder 文字序列的最前面，假裝是上一段的逐字稿，所以是文字接在文字前面，不是接在音檔前面。
它有用的原因是：聽到一個像「維特比」的音時，decoder 要在幾種拼法之間選，前文已經出現過 Andrew Viterbi，語言模型就會偏向這個拼法，就像人聽寫時先拿到一張名單。這發生在轉錄當下，所以是事前提示；事後校正是 llm 那個變體在做的事。
限制是 Whisper 原本就會把上一段的結果當前文，initial prompt 只是人工塞一段；faster-whisper 的批次模式每段獨立，所以提示會接在每個 30 秒片段前面。它只會偏向提示裡的拼法，聲音差太多時還是照聲音寫，這也是 prompt 變體只多拼對約 0.3% 專有名詞的原因之一。""")

# ---- order
N = len(S)
order = (S[0:19] + [sl(26)] + S[19:22] + [ref, sc, pc, sl(25), sl(27), sl(28), sl(29), sl(30), sl(35), sl(31), sl(32), sl(33), sl(36)]
         + S[36:40] + [ip] + S[40:41] + [ct] + S[41:52] + [sl(34)] + S[52:N])
drop = [sl(23), sl(24)]
assert len(set(map(id, order))) == len(order) and len(order) == N - 2 + 5, (len(order), N)
sld_ids = prs.slides._sldIdLst
by_id = {s.slide_id: el for el, s in zip(list(sld_ids), prs.slides)}
order_ids = [s.slide_id for s in order]
for el in list(sld_ids):
    sld_ids.remove(el)
for sid in order_ids:
    sld_ids.append(by_id[sid])
for d in drop:
    rid = next(r for r, rel in prs.part.rels.items() if rel.target_part is d.part)
    prs.part.drop_rel(rid)
for s in (ref, sc, pc, ct, ip):
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = WHITE
prs.save(OUT)
print(f"saved {OUT}: {len(order)} slides (was {N})")
