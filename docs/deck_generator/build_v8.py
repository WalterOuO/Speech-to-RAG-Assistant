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


# ---------------------------------------------------------------- v8: review comments on the user's hand-edited v7
from copy import deepcopy

EMU = 914400
S = list(prs.slides)
sl = lambda n: S[n - 1]  # numbering of the user's v7
N0 = len(S)


def title_box(s):
    return next(sh for sh in s.shapes if sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05 and abs(sh.left / EMU - 0.79) < 0.05)


def title_of(s):
    return title_box(s).text_frame.text.strip()


expect = {9: "系統架構設計 4", 10: "系統架構設計 5", 11: "API：上傳與入庫", 12: "API：檢索與問答", 18: "評估流程：一次只改一層",
          20: "ASR_opt：四個逐字稿實驗", 21: "規則 1：ASR 指標", 22: "ASR_opt 的拒答", 23: "ASR_opt：各版本的分數",
          24: "ASR_opt：和 baseline 成對比較", 25: "關鍵發現", 26: "ASR_opt 的結論", 27: "retrieval_opt：先找出檢索的問題",
          28: "策略：對症", 43: "系統實測：上傳期間提問的延遲", 55: "驗證：摘要要配上 reranker"}
for n, t in expect.items():
    assert title_of(sl(n)).startswith(t), (n, title_of(sl(n)))


def _frames(s):
    for sh in s.shapes:
        if sh.has_table:
            for row in sh.table.rows:
                for cell in row.cells:
                    yield cell.text_frame
        elif sh.has_text_frame:
            yield sh.text_frame
    yield s.notes_slide.notes_text_frame


def rep(s, old, new):
    """Replace text exactly once on the slide (shapes, table cells, notes). The first run's format is kept."""
    hits = 0
    for tf in _frames(s):
        for p in tf.paragraphs:
            runs = p.runs
            joined = "".join(r.text for r in runs)
            if old not in joined:
                continue
            hits += 1
            one = next((r for r in runs if old in r.text), None)
            if one is not None:
                one.text = one.text.replace(old, new)
            else:
                runs[0].text = joined.replace(old, new)
                for r in runs[1:]:
                    r.text = ""
    assert hits == 1, (old, hits)


def set_title(s, t):
    runs = title_box(s).text_frame.paragraphs[0].runs
    runs[0].text = t
    for r in runs[1:]:
        r.text = ""


def set_lines(tf, lines, clone=0):
    """Rewrite a text frame as one paragraph per line; new paragraphs copy paragraph `clone`'s format.
    A line is a str or a list of run texts (copies the runs of the cloned paragraph in order)."""
    src = deepcopy(tf.paragraphs[clone]._p)
    for p in tf.paragraphs[len(lines):]:
        p._p.getparent().remove(p._p)
    while len(tf.paragraphs) < len(lines):
        tf.paragraphs[-1]._p.addnext(deepcopy(src))
    for p, line in zip(tf.paragraphs, lines):
        texts = [line] if isinstance(line, str) else line
        for i, r in enumerate(p.runs):
            r.text = texts[i] if i < len(texts) else ""


def tbl(s):
    return next(sh for sh in s.shapes if sh.has_table)


def shape(s, start):
    hits = [sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip().startswith(start)]
    assert len(hits) == 1, (start, len(hits))
    return hits[0]


def drop(sh):
    sh._element.getparent().remove(sh._element)


def drop_para(tf, start):
    hits = [p for p in tf.paragraphs if "".join(r.text for r in p.runs).startswith(start)]
    assert len(hits) == 1, (start, len(hits))
    hits[0]._p.getparent().remove(hits[0]._p)
    return "".join(r.text for r in hits[0].runs)


def note_add(s, para):
    tf = s.notes_slide.notes_text_frame
    tf.paragraphs[-1]._p.addnext(deepcopy(tf.paragraphs[-1]._p))
    runs = tf.paragraphs[-1].runs
    runs[0].text = para
    for r in runs[1:]:
        r.text = ""


def drop_row(t, first_cell):
    rows = [tr for tr in t._tbl.tr_lst if "".join(t_.text or "" for t_ in tr.iter(qn("a:t"))).startswith(first_cell)]
    assert len(rows) == 1, (first_cell, len(rows))
    t._tbl.remove(rows[0])


def drop_col(t, idx):
    grid = t._tbl.tblGrid
    grid.remove(grid.gridCol_lst[idx])
    for tr in t._tbl.tr_lst:
        tr.remove(tr.tc_lst[idx])


def table_fonts(t, delta):
    for row in t.rows:
        for cell in row.cells:
            for p in cell.text_frame.paragraphs:
                for r in p.runs:
                    if r.font.size:
                        r.font.size = Pt(r.font.size.pt + delta)


def row_heights(t, head, body):
    for i, row in enumerate(t.rows):
        row.height = Inches(head if i == 0 else body)


def bullets(s, x, y, w, h, head, items, size=9.5):
    text(s, x, y, w, 0.28, [(head, {"bold": True, "size": 11, "color": DARK})])
    text(s, x, y + 0.3, w, h - 0.3, [(t, {"bullet": True, "size": size}) for t in items], gap=2)


# ---- 9: the GPU trade-off moves to the appendix (43); "measure, don't estimate" is dropped; a bigger table
s = sl(9)
for sh in [sh for sh in s.shapes if 4.1 < sh.top / EMU < 5.1]:
    drop(sh)
drop(tbl(s))  # rebuilt with the model and why it was chosen; "grows with input?" goes into the peak cell
t9 = table(s, 0.8, 1.68, 8.4, [
    ["元件", "模型", "選型理由（表現／硬體）", "實測高峰", "放哪裡", "放哪的理由"],
    ["LLM", "qwen3:8b\n（Q4_K_M）", "硬體：8B 量化後 5.23 GB，放得進 8 GB，能和 turbo 同時跑（不 OOM，溢出時提問變慢）；14B 約 9 GB，單獨就超過 8 GB", "顯存 5.77 GiB", "GPU", "最重，提問要快"],
    ["ASR", "whisper-large-v3-turbo", "表現：3b 實測的三個候選裡轉錄最準；硬體：三個候選裡顯存最省",
     ("顯存 2.6–3.2 GB（推算）；RAM 每小時 1.06 GB，隨時長成長", RED), "GPU", "轉錄量大，放 CPU 太慢"],
    ["Reranker", "bge-reranker-base", "硬體：web 只剩約 1.3 GB 可加，v2-m3 這類大 reranker 要多約 1.2 GB，還會排擠 embedding，CPU 延遲也較高；"
     "base 小一半，在 RAM 限制內延遲最低（CPU 每題 1.32 秒）", "RAM 約 1.6 GB", "CPU", "不和 qwen 搶 GPU"],
    ["Embedding", "bge-small-en-v1.5", "表現：Harrier-270M 有機會更好，但 qwen 的 context 讓 chunk 最多約 500 token，長上下文優勢用不上；"
     "硬體：bge-small 最小（約 130 MB）、CPU 每題 14 毫秒，也把 RAM 留給 reranker", "提問 RAM 0.6 GB；入庫顯存 0.3 GB", "CPU／GPU",
     "入庫在 worker 用 GPU；提問在 web 用 CPU"],
    ["BM25", "Qdrant/bm25\n（FastEmbed）", "表現：人名、公司名這類罕見詞要字面比對，dense 向量做不好；硬體：不是神經網路，只有斷詞和 hash",
     "RAM 增加 < 1 MiB", "CPU", "很輕，CPU 就夠"],
], col_w=[0.8, 1.35, 2.85, 1.35, 0.6, 1.45], size=8.5, head_size=9, row_h=0.55, bold_cols=(0,), left_cols=(0, 1, 2, 3, 5))
t9.rows[0].height = Inches(0.34)
rep(s, "embedding 用 bge-small 英文版，因為資料是英文 podcast。",
    "embedding 用 bge-small 英文版。我評估過 Harrier-OSS-v1-270M 這類較新的模型，它有機會更好，但 qwen 的 context 只有 8K，前 5 名加前後段共 15 個 chunk，每個 chunk 最多約 500 token，長上下文的優勢發揮不了；不如選最小、最快的 bge-small，也把 web 的 RAM 留給 reranker。這部分是推估，細節在補充頁「換模型」。")
rep(s, "reranker 是 cross-encoder，把問題和 chunk 一起讀，比單純比向量準；",
    "reranker 選 bge-reranker-base：web 只剩約 1.3 GB 可以加，v2-m3 這類大 reranker 要多約 1.2 GB，還會排擠 embedding，在 CPU 上的延遲也比較高；base 小一半，在 RAM 限制內延遲最低。它是 cross-encoder，把問題和 chunk 一起讀，比單純比向量準；")
rep(s, "每個元件要回答兩個問題：高峰用多少，用量是固定的還是會跟著輸入成長。",
    "每個元件交代三件事：選哪個模型、為什麼選它，從模型表現和硬體限制兩方面講；實測高峰用多少；放 GPU 還是 CPU。只有 turbo 的 RAM 會跟著輸入成長，所以標成紅色。")
rep(s, "要和 turbo 輪流用 8 GB 顯卡，8B 是放得下的最大尺寸，14B 量化後約 9 GB 就放不下了；",
    "可以和 turbo 同時在 8 GB 顯卡上跑：實測同時轉錄和提問不會 OOM，只是有 1.6 到 2.0 GB 溢出到系統 RAM，提問變慢 5 到 7 倍。14B 量化後約 9 GB，單獨就超過 8 GB，所以 8B 是合理的上限；")
notes_tf = s.notes_slide.notes_text_frame
gpu_note = drop_para(notes_tf, "把 GPU 上的兩個模型加起來")
drop_para(notes_tf, "另外這一步一定要實測")

# ---- 10: upload (async) on the left, ask (sync) on the right
s = sl(10)
left = [sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top / EMU - 1.72) < 0.02 and sh.left / EMU < 1]
left += [shape(s, "提問（同步）"), shape(s, "使用者在等")]
right = [sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top / EMU - 1.72) < 0.02 and 5 < sh.left / EMU < 5.2]
right += [shape(s, "上傳（非同步）"), shape(s, "背景處理")]
assert len(left) == len(right) == 3
for a, b in zip(left, right):
    a.left, b.left = b.left, a.left
rep(s, "提問是同步路徑，使用者在等，所以只做檢索、rerank 和 qwen 回答一次。上傳是非同步路徑，重的工作都放這裡。",
    "上傳是非同步路徑，重的工作都放這裡；提問是同步路徑，使用者在等，所以只做檢索、rerank 和 qwen 回答一次。")

# ---- 11: the per-episode summary moves to the strategy slide (28); the old chunking had a 20-character overlap
s = sl(11)
info = shape(s, "每集摘要")
drop_para(info.text_frame, "每集摘要")
info.text_frame.paragraphs[-1].runs[-1].text = " 1000 字元切一刀、overlap 20 字元"
info.height = Inches(0.5)
ib = next(sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top / EMU - 4.05) < 0.05 and sh.width / EMU > 8)
ib.height = Inches(0.62)
note_add(s, "黃色是 retrieval_opt 改過的切段；原本是每 1000 字元切一刀，chunk 之間只重疊 20 字元。")

# ---- 12: the bottom box explains the two halves of the hybrid search
s = sl(12)
info = shape(s, "全部在本機")
set_lines(info.text_frame, [["混合檢索 dense：", "bge-small 把問題轉成 dense 向量，和每個 chunk 的 dense 向量比語意相似度"],
                            ["混合檢索 sparse：", "FastEmbed 的 BM25 把問題斷詞、轉成 sparse 向量，和每個 chunk 的 sparse 向量比關鍵字"],
                            ["黃色：", "retrieval_opt（V4）新增的環節；原本混合檢索直接取前 5 名"]])
rep(s, "從Streamlit輸入問題後先在 Qdrant 做混合檢索：用 dense 向量加 BM25，最後用 RRF 融合分數。",
    "從Streamlit輸入問題後先在 Qdrant 做混合檢索，問題會被轉換兩次：bge-small 把它轉成 dense 向量，和每個 chunk 的 dense 向量比語意相似度；FastEmbed 的 BM25 把它斷詞、轉成 sparse 向量，和每個 chunk 的 sparse 向量比關鍵字。兩邊各排出名次，再用 RRF 融合。")

# ---- 18
s = sl(18)
set_title(s, "優化階段")

# ---- 20: how the glossary is built; the guard counts words
s = sl(20)
for sh in s.shapes:
    y = sh.top / EMU
    if sh.shape_type == 1 and sh.width / EMU > 4 and abs(y - 1.35) < 0.05:
        sh.height = Inches(1.6)
    elif 3.1 < y < 5.0:
        sh.top = int(sh.top - Inches(0.12))
        if sh.shape_type == 1 and sh.width / EMU > 4:
            sh.height = Inches(1.6)
rep(s, "字數變動 > 5% 就退回原文", "單字數變動 > 5% 就退回原文")
foot = shape(s, "防止偷看答案")
foot.top, foot.width, foot.height = Inches(4.78), Inches(8.4), Inches(0.42)
set_lines(foot.text_frame, ["詞表怎麼建：metadata 集名裡的大寫詞，加上 27 集以外 173 集逐字稿裡、不在句首且出現 ≥ 3 次的大寫詞，"
                            "依出現次數排序；評估的 27 集逐字稿完全不用"])
rep(s, "詞表只來自評估以外的 173 集，避免偷看答案。",
    "詞表的來源有兩個：metadata 集名裡的大寫詞，以及 27 集以外 173 集逐字稿裡、不在句首而且出現至少 3 次的大寫詞，依出現次數排序。評估的 27 集逐字稿完全沒用到，避免偷看答案；集名是產品上傳時本來就知道的資訊。")

# ---- 21: drop the occurrence-count column, rename the share column, a bigger table
s = sl(21)
t = tbl(s).table
assert t.cell(0, 3).text_frame.text.startswith("專有名詞（次數）") and t.cell(0, 4).text_frame.text == "占全部次數"
drop_col(t, 3)
set_lines(t.cell(0, 3).text_frame, ["專有名詞答對比例"])
for i, w in enumerate([1.3, 1.15, 1.85, 1.6, 1.25, 1.25]):
    t.columns[i].width = Inches(w)
row_heights(t, 0.42, 0.42)
table_fonts(t, 1)
info = shape(s, "規則（看結果前凍結）")
drop_para(info.text_frame, "prompt_llm 的 WER 比 baseline")
info.top, info.height = Inches(4.0), Inches(1.0)

# ---- 22, 23, 24, 26: adcut is dropped (it failed rule 1; slides 20, 21 still show why)
s = sl(22)
set_title(s, "ASR_opt 的拒答：baseline 與三個變體")
t = tbl(s).table
drop_row(t, "adcut")
row_heights(t, 0.32, 0.32)
rep(s, "q28、q80 五個版本都沒找到", "q28、q80 四個版本都沒找到")
rep(s, "這頁是 baseline 和四個變體的拒答。", "這頁是 baseline 和三個變體的拒答。")
rep(s, "q28、q80 在五個版本都沒找到", "q28、q80 在四個版本都沒找到")
rep(s, "；adcut 的拒答最多，有 7 題是檢索沒找到。", "。")

s = sl(23)
t = tbl(s).table
drop_row(t, "adcut")
t.cell(1, 2).text_frame.paragraphs[0].runs[0].font.color.rgb = GREEN  # baseline is now the best CP
row_heights(t, 0.47, 0.54)
rep(s, "這頁是 baseline 和四個變體的 RAGAS 分數。", "這頁是 baseline 和三個變體的 RAGAS 分數。")
rep(s, "CR 最好的是 baseline，CP 是 adcut，AC 是 prompt", "CR 和 CP 最好的是 baseline，Faithfulness 是 prompt_llm，AC 是 prompt")

s = sl(24)
t = tbl(s).table
drop_row(t, "adcut")
row_heights(t, 0.5, 0.56)
rep(s, "四個變體、四個指標的信賴區間都包含 0", "三個變體、四個指標的信賴區間都包含 0")
rep(s, "adcut 沒通過規則 1，列出來只當參考；Faithfulness", "Faithfulness")
rep(s, "這頁是四個變體和 baseline 逐題成對比較的結果。", "這頁是三個變體和 baseline 逐題成對比較的結果。")
rep(s, "四個變體在四個指標上的信賴區間全部包含 0", "三個變體在四個指標上的信賴區間全部包含 0")
rep(s, "adcut 沒有通過 ASR 指標，這裡列出來只當參考：它唯一平均上升的是 Context Precision，因為前 5 名裡的廣告 chunk 變少了，但幅度很小，也不顯著。", "")

s = sl(26)
gt = tbl(s)
drop_row(gt.table, "adcut")
row_heights(gt.table, 0.5, 0.5)
table_fonts(gt.table, 1)
for i, w in enumerate([1.15, 2.55, 1.6, 1.55, 1.55]):
    gt.table.columns[i].width = Inches(w)
notes(s, """ASR_opt 的結論是保留 baseline，用兩種證據判斷。
第一是 ASR 指標：三個變體的改善都在專有名詞出現次數的 0.5% 以內，答案關鍵詞幾乎沒變，碰不到答案。
第二是成對比較：三個變體在四個指標上都和 baseline 分不出差別。
表格右邊兩欄是交叉驗證三組各自的差，正負不一，和切點洗牌的雜訊一致。既然沒有變體有可測得的好處，就保留最簡單的 baseline，產品也不必多跑一次 qwen。""")
info = shape(s, "ASR 指標")
drop_para(info.text_frame, "交叉驗證")
drop_para(info.text_frame, "成本")
rep(s, "；adcut 連規則 1 都沒過", "")
rep(s, "四個變體在 CR、CP", "三個變體在 CR、CP")
rb = next(sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top / EMU - 3.35) < 0.05)
rb.top, rb.height = Inches(3.75), Inches(1.15)
shape(s, "選 baseline 的理由").top = Inches(3.8)
info.top, info.height = Inches(4.12), Inches(0.72)


# ---- 25: the undecided case is not shown
s = sl(25)
for st in ("1", "題次待定"):
    drop(next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip() == st and sh.left / EMU > 8))
for start, x in (("29", 6.25), ("題次是洗牌", 6.25), ("4", 7.75), ("題次是真效果", 7.75)):
    sh = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip() == start and sh.left / EMU > 6)
    sh.left, sh.width = Inches(x), Inches(1.3)
rep(s, "4 個變體合計 34 題次", "4 個變體合計 34 題次，33 題次可判讀")
rep(s, "結果 34 題次裡 29 題次是洗牌，只有 4 題次是真效果，1 題次待定。",
    "結果在可判讀的 33 題次裡，29 題次是洗牌，只有 4 題次是真效果；另外 1 題次答案附近有好幾段文字不同，無法判讀。")

# ---- 27: one table (the 15 questions whose CR is not full) replaces the four numbers; recounted 2026-12-02
s = sl(27)
for sh in [sh for sh in s.shapes if sh.has_text_frame and 1.3 < sh.top / EMU < 2.6]:
    drop(sh)
t = table(s, 0.8, 1.35, 8.4, [["前 5 名中來自正確那一集的 chunk 數", "5", "4", "3", "2", "1", "合計"],
                              ["CR 沒滿分的題數", "6", "4", "2", "3", "0", "15"]],
          col_w=[3.0] + [0.9] * 6, size=13, head_size=10.5, row_h=0.42, bold_cols=(0,))
for c in (1, 2):
    t.cell(1, c).fill.fore_color.rgb = YELLOW_SOFT
for c in (4, 5):
    t.cell(1, c).fill.fore_color.rgb = ROW_ALT
text(s, 3.35, 2.24, 2.7, 0.3, [("10 / 15 題：集對了、段錯了", {"bold": True, "size": 11, "color": DARK})], align=PP_ALIGN.CENTER)
text(s, 6.2, 2.24, 2.4, 0.3, [("3 / 15 題：被別集擠掉", {"size": 11, "color": MUTED})], align=PP_ALIGN.CENTER)
set_lines(shape(s, "多數題的前 5 名").text_frame,
          ["CR 沒滿分的 15 題裡，10 題的前 5 名有 4–5 個 chunk 來自正確那一集，卻沒有含答案的那一段",
           "只有 3 題的前 5 名多半來自別集，例如 q80 被 Nintendo 那集佔走"])
notes(s, """進入 retrieval_opt 前，我先觀察 baseline 的 70 題，找出檢索的問題。
第一個問題是切段很粗糙：ASR 稿每集是一整行，前 5 名的 350 個 chunk 只有 22 個剛好結束在句尾，其他都在句子中間被切斷；chunk 之間又只重疊 20 字元，這也是切點洗牌的根源。
第二個問題是找對集、但找錯段。70 題裡 CR 沒滿分的有 15 題，也就是有些標準答案的陳述，在前 5 個 chunk 裡找不到依據。表格是這 15 題的前 5 名裡，有幾個 chunk 來自答案所在的那一集。
10 題有 4 到 5 個 chunk 來自正確那一集，卻沒有含答案的那一段，這是找對集、找錯段；只有 3 題的前 5 名多半來自別集，例如 q80 問 Trip Hawkins 最喜歡的遊戲，前 5 名被 Nintendo 那集佔走。所以主要要解決的是同一集裡找錯段，這也是選 reranker 的原因。""")

# ---- 28: the rejected ideas go to the appendix; the summary details (from 11) take their place
s = sl(28)
drop(shape(s, "刷掉的點子"))
row_heights(tbl(s).table, 0.44, 0.46)
box(s, 0.8, 4.25, 8.4, 0.62, fill=ROW_ALT)
text(s, 0.95, 4.3, 8.1, 0.55, [[("③ 每集摘要怎麼做：", {"bold": True, "size": 11, "color": DARK}),
                                ("上傳時，qwen 把逐字稿每 2,500 字摘成 3 句，再合併成 50 字以內，加在該集每個 chunk 開頭；"
                                 "摘要存進索引，提問時不用再呼叫 LLM", {"size": 11})]])
notes_tf = s.notes_slide.notes_text_frame
rejected = [drop_para(notes_tf, "下面是刷掉的點子"), drop_para(notes_tf, "刷掉的點子裡還有 Parent-Child Chunking")]
note_add(s, "③ 每集摘要的做法：上傳時用 qwen 把逐字稿每 2,500 字摘成 3 句，再合併成 50 字以內的一段，加在該集每個 chunk 開頭。摘要在上傳時寫一次、存進索引，提問時不用再呼叫 LLM，所以不會讓提問變慢。考慮過但沒做的點子放在補充頁。")

# ---- 43: the GPU trade-off from 9 joins the measured latency
s = sl(43)
for gt in [sh for sh in s.shapes if sh.has_table]:
    row_heights(gt.table, 0.3, 0.3)
for start in ("同樣的情境差 5 倍", "要先等目前那次摘要呼叫"):
    shape(s, start).top = Inches(3.26)
ob = next(sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top / EMU - 3.85) < 0.05)
ob.left, ob.top, ob.width, ob.height = Inches(5.1), Inches(3.56), Inches(4.1), Inches(1.55)
fill = ob.fill.fore_color.rgb if ob.fill.type == 1 else ROW_ALT
ot = shape(s, "沒有 OOM")
ot.left, ot.top, ot.width, ot.height = Inches(5.22), Inches(3.86), Inches(3.9), Inches(1.22)
set_lines(ot.text_frame, [["沒有 OOM，但會變慢：", "專用顯存 7.9 GB 幾乎滿載，另溢出 1.6–2.0 GB 到共享 GPU 記憶體"],
                          ["機制：", "Windows WDDM 共享 GPU 記憶體＋NVIDIA 系統記憶體備援；Ollama 仍回報 qwen 100% 在 GPU"],
                          ["安全措施：", "偵測到 OOM 或 CUDA 錯誤就停掉容器；4 次都沒觸發"]])
for p in ot.text_frame.paragraphs:
    for r in p.runs:
        r.font.size = Pt(9)
text(s, 5.22, 3.6, 3.9, 0.28, [("為什麼沒有 OOM", {"bold": True, "size": 11, "color": DARK})])
box(s, 0.8, 3.56, 4.1, 1.55, fill=fill)
bullets(s, 0.92, 3.6, 3.9, 1.45, "GPU 加總放不下：已知的取捨",
        ["turbo 2.6–3.2 + qwen 約 6.2 ≈ 8.8–9.4 GB，超過 8 GB",
         "取捨：提問慢 5–7 倍，但不必排在上傳後面（第 1 步的需求）",
         "改進：轉錄完先卸載 turbo，或用 GPU 鎖讓提問先跑"])
note_add(s, gpu_note)

# ---- new appendix slide after 55: the ideas rejected in retrieval_opt (from 28)
ns = new_slide("retrieval_opt 更多點子")
text(ns, 0.8, 1.22, 8.4, 0.3, [("考慮過、但因為成本或風險沒做的策略", {"size": 11, "color": MUTED})])
table(ns, 0.8, 1.62, 8.4, [["點子", "為什麼沒做"],
                           ["完整版 Contextual Retrieval", "每個 chunk 叫一次 qwen：27 集約 4 小時，每集上傳多等約 9 分鐘，還佔 GPU"],
                           ["Parent-Child Chunking", "小 chunk 檢索、回傳所屬的大段，要多維護一層父段；父段邊界固定，又回到切點問題。⑤ 前後段視窗零成本做到同樣的事"],
                           ["HyDE／query 改寫", "每次提問多叫一次 qwen，回答時間約兩倍"],
                           ["Metadata Pre-filtering", "被別集擠掉的只有 3 題；題目不一定寫公司名，得先猜是哪一集，猜錯整題就救不回"],
                           ["MMR 去重", "可能刪掉同一集裡真正相關的段落，傷到 Context Recall"]],
      col_w=[2.4, 6.0], size=11, head_size=11, row_h=0.5, bold_cols=(0,), left_cols=(0, 1))
notes(ns, "\n".join(rejected + ["完整版 Contextual Retrieval 每個 chunk 都要叫一次 qwen，27 集大約要 4 小時，等於每上傳一集多等約 9 分鐘，還要佔用 GPU。HyDE 和 query 改寫每次提問都要多叫一次 qwen，回答時間大約變成兩倍。Metadata Pre-filtering：CR 沒滿分的 15 題裡，被別集擠掉的只有 3 題，而且題目不一定寫公司名，得先猜是哪一集，猜錯整題就救不回來。MMR 去重可能把同一集裡真正相關的段落去掉，傷到 Context Recall。"]))

# ---- design steps reordered: sync/async (v7 slide 10) becomes step 3, right after 1–2, so web and worker are
# introduced before the model-placement slide; model choice becomes step 4 (4a, 4b), measured placement step 5
STEPS = ["需求", "硬體預算", "同步／非同步", "選模型", "實測配置"]


def tracker(s, current):
    """Five chips above the title; current steps yellow, finished steps soft yellow, later steps grey."""
    for sh in [sh for sh in s.shapes if abs(sh.top / EMU - 0.16) < 0.02 and sh.height / EMU < 0.3]:
        drop(sh)
    w, gap = 1.62, 0.075
    for i, label in enumerate(STEPS, start=1):
        x = 0.8 + (i - 1) * (w + gap)
        if i in current:
            fill, color, bold = YELLOW, DARK, True
        elif i < min(current):
            fill, color, bold = YELLOW_SOFT, DARK, False
        else:
            fill, color, bold = ROW_ALT, MUTED, False
        box(s, x, 0.16, w, 0.25, fill=fill, line=None, radius=0.5, name=f"step{i}")
        text(s, x, 0.16, w, 0.25, [(f"{i}  {label}", {"bold": bold, "color": color})], size=8.5,
             anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER, gap=0, name=f"step{i} label")


def badge_num(s, old, new):
    hits = [sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip() == old and sh.width / EMU < 0.4]
    assert len(hits) == 1, (old, len(hits))
    hits[0].text_frame.paragraphs[0].runs[0].text = new


for n, cur in ((6, {1, 2}), (10, {3}), (7, {4}), (8, {4}), (9, {5})):
    tracker(sl(n), cur)

s = sl(6)
rep(s, "→ 第 3 步在預算內選模型", "→ 第 4 步在預算內選模型")

s = sl(10)
set_title(s, "系統架構設計 3：切開同步和非同步路徑")
badge_num(s, "5", "3")
rep(s, "第 4 步：8 GB 顯卡一次只承受一個 turbo", "第 2 步：只有一張 8 GB 顯卡，一次只承受一個轉錄")
rep(s, "第五步才輪到大家熟悉的架構元件，而它們都是從前面的約束推出來的。",
    "第三步先把系統切成兩條路徑，這是從第一步的需求直接推出來的：提問不能等，上傳可以慢。大家熟悉的架構元件都是從這裡推出來的，web 和 worker 這兩個容器，後面放模型時也會用到。")
rep(s, "worker 的 concurrency 設 1，因為 8 GB 顯卡一次只承受一個 turbo，多個上傳就排隊。",
    "worker 的 concurrency 設 1，因為只有一張 8 GB 顯卡，一次只承受一個轉錄，多個上傳就排隊。")

s = sl(7)
set_title(s, "系統架構設計 4a：ASR 排行榜初選")
rep(s, "第三步是在預算裡選模型，先選最關鍵的 ASR。", "第四步是在預算裡選模型，先選最關鍵的 ASR。")

s = sl(8)
set_title(s, "系統架構設計 4b：ASR 實測")

s = sl(9)
rep(s, "系統架構設計 4：先實測，再決定放哪裡", "系統架構設計 5：先實測，再決定放哪裡")
badge_num(s, "4", "5")
rep(s, "表現：3b 實測的三個候選裡轉錄最準", "表現：4b 實測的三個候選裡轉錄最準")
rep(s, "第四步，把選出的模型逐一實測，再決定它放 GPU 還是 CPU。", "第五步，把選出的模型逐一實測，再決定它放 GPU 還是 CPU，也就是放進第三步的 web 還是 worker。")

sld = prs.slides._sldIdLst
order = list(sld)
el10 = order[9]
sld.remove(el10)
order[5].addnext(el10)

# ---- order: the new slide right after 55
sld = prs.slides._sldIdLst
ids = list(sld)
new_id = ids[-1]
sld.remove(new_id)
ids[54].addnext(new_id)

# ---- two appendix slides after 43: how to make questions keep their speed (a design, not measured yet)
pa = new_slide("改進方向 1：提問為什麼慢，先從模型下手")
text(pa, 0.8, 1.22, 8.4, 0.3, [("依第 43 頁的實測拆出兩個原因；以下的省量是推估，還沒實測", {"size": 11, "color": MUTED})])
for x, num, head, body in (
        (0.8, "1", "顯存溢出", "qwen 5.77 GiB + turbo 轉錄中 2.6–3.2 GB，超過可用的 7.4–7.8 GB → 溢出 1.6–2.0 GB，提問慢 5–7 倍"),
        (5.1, "2", "Ollama 一次只處理一個請求", "摘要也由 qwen 寫，每次 20–40 秒；提問要排在它後面，和顯存無關 → 換模型解決不了，交給系統設計")):
    box(pa, x, 1.6, 4.1, 1.05)
    badge(pa, x + 0.12, 1.7, num, d=0.3, size=11)
    text(pa, x + 0.5, 1.68, 3.5, 0.32, [(head, {"bold": True, "size": 12, "color": DARK})])
    text(pa, x + 0.12, 2.02, 3.86, 0.6, [(body, {"size": 10})])
table(pa, 0.8, 2.82, 8.4, [
    ["針對原因 1 的做法", "預估省多少", "代價"],
    ["ASR：turbo 改 int8 權重（faster-whisper int8_float16）", "權重約 1.6 → 0.8 GB", "要重驗 WER 和專有名詞"],
    ["ASR：batch 16 → 4–8", "轉錄時的暫存變少", "轉錄變慢；上傳本來就允許慢"],
    ["LLM：KV cache 改 8-bit（Ollama 開 flash attention + q8_0）", "8K context 約 1.2 → 0.6 GB", "要重評 Faithfulness 和 AC"],
    ["LLM：qwen 常駐（keep_alive = −1）", "不省顯存", "免得被擠出去後重新載入"],
], col_w=[4.3, 2.0, 2.1], size=10, head_size=10, row_h=0.34, bold_cols=(), left_cols=(0, 1, 2))
box(pa, 0.8, 4.65, 8.4, 0.45, fill=YELLOW_SOFT, line=None)
text(pa, 0.95, 4.67, 8.1, 0.4, [[("合計推估：", {"bold": True, "size": 11, "color": DARK}),
                                 ("turbo 轉錄中約 1–1.5 GB + qwen 約 5.2 GB ≈ 6.2–6.7 GB，低於 7.4 GB → 不溢出，而且不用換 LLM", {"size": 11})]],
     anchor=MSO_ANCHOR.MIDDLE)
notes(pa, """這頁和下一頁是改進方向：怎麼讓提問幾乎不被降速，顯存不夠時只讓 ASR 變慢。這兩頁是設計，還沒實作和實測，上面的省量都是推估。
先看清楚提問為什麼慢。第 43 頁的實測有兩個原因。第一是顯存溢出：qwen 5.77 GiB 加上轉錄中的 turbo，超過可用的 7.4 到 7.8 GB，溢出 1.6 到 2.0 GB，提問慢 5 到 7 倍。第二是 Ollama 一次只處理一個請求，摘要也是 qwen 寫的，每次 20 到 40 秒，提問要排在後面；這和顯存無關，換模型解決不了，要靠下一頁的系統設計。
針對第一個原因，先從模型下手，因為 ASR 慢一點沒關係，所以優先壓 ASR：turbo 改成 int8 權重，約從 1.6 GB 降到 0.8 GB；batch 從 16 降到 4 到 8，轉錄時的暫存變少。代價是要重新驗證 WER 和專有名詞，轉錄也會變慢。
LLM 這邊不用換模型：開 flash attention，把 KV cache 改成 8-bit，8K context 的 KV cache 約從 1.2 GB 降到 0.6 GB，但要重評 Faithfulness 和 Answer Correctness；再讓 qwen 常駐，避免被擠出去後重新載入。
合起來推估約 6.2 到 6.7 GB，低於 7.4 GB，就不會溢出。下一步是在 3b 那 20 分鐘的音檔上量 int8 的 WER，再重做第 43 頁的實測。""")

pb = new_slide("改進方向 2：系統設計，提問優先")
text(pb, 0.8, 1.22, 8.4, 0.3, [("針對原因 2，也處理模型壓不下來的情況；代價全部由上傳承擔", {"size": 11, "color": MUTED})])
steps = [("1", "提問旗標", "web 收到提問時，Redis 計數 +1；回答完 −1"),
         ("2", "worker 讓路", "每轉完一個 ASR batch、每次送摘要前檢查旗標；有提問就暫停"),
         ("3", "摘要可中斷", "用串流呼叫；看到旗標就斷線，Ollama 停止生成，之後重做那一段；每段 2,500 → 1,000 字")]
for i, (num, head, body) in enumerate(steps):
    x = 0.8 + i * 2.9
    box(pb, x, 1.62, 2.6, 1.55)
    badge(pb, x + 0.12, 1.72, num, d=0.3, size=11)
    text(pb, x + 0.5, 1.7, 2.0, 0.32, [(head, {"bold": True, "size": 12, "color": DARK})])
    text(pb, x + 0.12, 2.08, 2.36, 1.05, [(body, {"size": 10})])
    if i < 2:
        arrow(pb, x + 2.62, 2.4, x + 2.88, 2.4)
box(pb, 0.8, 3.35, 8.4, 0.62, fill=ROW_ALT)
text(pb, 0.95, 3.38, 8.1, 0.56, [[("最後手段：", {"bold": True, "size": 11, "color": DARK}),
                                  ("模型壓完還會溢出時，暫停期間直接卸載 turbo，騰出約 2.3 GB；重新載入實測約 8.5 秒，由上傳承擔", {"size": 11})]],
     anchor=MSO_ANCHOR.MIDDLE)
text(pb, 0.8, 4.1, 8.4, 0.95, [
    ("提問最多被拖一個 batch 的時間（幾秒內）；ASR 和摘要被暫停、重做或重新載入，上傳變慢，符合第 1 步的需求", {"bullet": True, "size": 11}),
    ("驗證順序：先在本機量模型（不花 API）→ 用 TDD 實作優先機制 → 重做上傳期間提問的實測；只有模型設定改了才重評", {"bullet": True, "size": 11})], gap=4)
notes(pb, """第二個原因是 Ollama 一次只處理一個請求，要靠系統設計。做法分三步。
第一，提問旗標：web 收到提問時，在 Redis 把計數加一，回答完減一。
第二，worker 讓路：worker 每轉完一個 ASR batch、每次送摘要給 qwen 之前，都檢查這個旗標；有提問就先暫停，等計數歸零再繼續。這樣提問進來時，GPU 上幾乎沒有 ASR 在跑。
第三，摘要可以中斷：摘要改用串流呼叫，worker 一看到旗標就斷開連線，Ollama 會停止生成，之後再重做那一段；再把每段從 2,500 字切短到 1,000 字，被打斷時浪費的時間比較少。這直接解決要先等 20 到 40 秒摘要的問題。
如果模型壓完還是會溢出，最後手段是暫停期間直接卸載 turbo，騰出約 2.3 GB；重新載入實測約 8.5 秒，但這段時間由上傳承擔。
結果是提問最多被拖一個 batch 的時間，幾秒以內；所有代價都由上傳吸收，這正是第一步定的需求：上傳晚幾分鐘沒關係，提問不能等。
驗證的順序是：先在本機量模型的顯存和 WER，不花 API 費用；再用 TDD 實作優先機制；最後重做上傳期間提問的實測。只有模型設定真的改了，才需要重評。""")

ids = list(sld)
for el in reversed(ids[-2:]):
    sld.remove(el)
    ids[42].addnext(el)

# ---- five appendix slides after "retrieval_opt 更多點子": how swapping models constrain each other (discussion, not measured)
EST = "除了標「實測」的，都是用參數量推估（fp32 權重 ≈ 參數量 × 4 bytes）；embedding 和 reranker 都放 CPU"


def head_row(t, h=0.34):
    t.rows[0].height = Inches(h)


m1 = new_slide("換模型的前提：四條限制")
text(m1, 0.8, 1.22, 8.4, 0.3, [(EST, {"size": 10.5, "color": MUTED})])
head_row(table(m1, 0.8, 1.62, 8.4, [
    ["限制", "數值", "卡住的選擇"],
    ["A. web 的 RAM\n提問：embedding + reranker", "峰值約 1.6 GB（實測），上限 3G；compose 合計 14.5G，WSL2 約 15.8 GB → 只剩約 1.3 GB 能加",
     "兩個模型的增量合計 ≤ 約 1.3 GB"],
    ["B. worker 的 RAM\n入庫：embedding 改 CPU", "4.29 小時那集峰值 5.1 GB（實測），上限 7G → 剩約 1.9 GB", "只卡 embedding"],
    ["C. qwen 的 context\nnum_ctx = 8192", "15 個 chunk（前 5 名各帶前後 1 段）+ 提示詞和問題 + 回答", "每個 chunk 約 450–500 token"],
    ["D. reranker 的讀取長度", "bge-reranker-base 最多讀 512 token，更長的被截掉", "chunk ≤ 512 token；v2-m3 讀得更長，但 CPU 延遲隨長度增加"],
], col_w=[2.3, 3.6, 2.5], size=10, head_size=10, row_h=0.62, bold_cols=(0,), left_cols=(0, 1, 2)))
notes(m1, """這幾頁整理換模型時的牽制關係，是討論的結果，還沒實測；除了標實測的數字，都是用參數量推估，fp32 權重大約是參數量乘 4 bytes。前提是 embedding 和 reranker 都放 CPU。
一共有四條限制。A 是 web 的 RAM：提問時 web 要同時放 embedding 和 reranker，現在峰值約 1.6 GB，上限 3G；compose 的上限加起來 14.5G，WSL2 只有約 15.8 GB，所以只剩約 1.3 GB 能加給 web，兩個模型的增量合計要在這以內。
B 是 worker 的 RAM：入庫時 worker 要放 embedding，改成 CPU 之後模型就在 RAM 裡；最長那集 4.29 小時峰值 5.1 GB，上限 7G，剩約 1.9 GB。
C 是 qwen 的 context：num_ctx 8192 要放 15 個 chunk，也就是前 5 名各帶前後一段，再加提示詞、問題和回答，所以每個 chunk 只能約 450 到 500 token。
D 是 reranker 的讀取長度：bge-reranker-base 最多讀 512 token，更長的會被截掉；v2-m3 讀得更長，但 CPU 延遲會隨長度增加。""")

m2 = new_slide("換模型：RAM 只夠換一個")
text(m2, 0.8, 1.22, 8.4, 0.3, [("限制 A：embedding 和 reranker 都在 web 裡，共用約 1.3 GB，增量要一起算（fp32 推估）", {"size": 10.5, "color": MUTED})])
NO, OK, MAYBE = RED, GREEN, DARK
head_row(table(m2, 0.8, 1.62, 3.9, [
    ["模型", "比現在多用"],
    ["reranker：bge-reranker-base（現在）", "0"],
    ["reranker：bge-reranker-v2-m3", "約 +1.2 GB"],
    ["embedding：bge-small-en-v1.5（現在）", "0"],
    ["embedding：Harrier-OSS-v1-270M", "約 +1.0 GB"],
    ["embedding：nomic-embed-text-v1.5", "約 +0.4 GB"],
    ["embedding：Qwen3-Embedding-0.6B", "約 +2.3 GB"],
], col_w=[2.75, 1.15], size=9.5, head_size=10, row_h=0.3, bold_cols=(), left_cols=(0,)))
head_row(table(m2, 4.95, 1.62, 4.25, [
    ["組合", "web 增量", "放得進？"],
    ["v2-m3 + bge-small", "約 +1.2", ("勉強", MAYBE)],
    ["v2-m3 + nomic", "約 +1.6", ("不行", NO)],
    ["v2-m3 + Harrier", "約 +2.2", ("不行", NO)],
    ["base + Harrier", "約 +1.0", ("可以", OK)],
    ["base + Qwen3-0.6B", "約 +2.3", ("不行；worker 也放不下", NO)],
], col_w=[1.6, 0.9, 1.75], size=9.5, head_size=10, row_h=0.35, bold_cols=(), left_cols=(0,)))
box(m2, 0.8, 3.92, 8.4, 0.9, fill=ROW_ALT)
text(m2, 0.95, 3.97, 8.1, 0.82, [
    ([("只能換一個：", {"bold": True, "color": DARK}), ("reranker 換 v2-m3 → embedding 只能留 bge-small；embedding 換 Harrier → reranker 只能留 base", {})], {"bullet": True, "size": 10}),
    ([("兩個都換的三條路：", {"bold": True, "color": DARK}), ("降精度或量化（RAM 約減半，但 CPU 上更慢、要重評）；從 worker 或 frontend 挪 RAM（要降低時長或檔案上限）；加大 WSL2（吃掉 Windows 和 Ollama 的 RAM）", {})], {"bullet": True, "size": 10}),
], gap=3)
notes(m2, """限制 A 是最緊的：embedding 和 reranker 都在 web 裡，增量要一起算，只有約 1.3 GB。
左邊是各模型比現在多用多少 RAM：reranker 換成 v2-m3，參數從約 2.8 億變 5.7 億，約多 1.2 GB；embedding 換 Harrier 約多 1.0 GB，nomic 約多 0.4 GB，Qwen3-Embedding-0.6B 約多 2.3 GB。
右邊是組合：v2-m3 配 bge-small 約多 1.2 GB，勉強放得下；v2-m3 配 nomic 或 Harrier 都超過；base 配 Harrier 約多 1.0 GB，放得下；base 配 Qwen3 約多 2.3 GB，放不下，worker 也放不下。
所以只能換一個：reranker 換 v2-m3，embedding 只能留 bge-small；embedding 換 Harrier，reranker 只能留 base。
想兩個都換，只有三條路：模型改 bf16 或 int8 量化，RAM 約減半，但在 CPU 上通常更慢，分數也要重評；從 worker 或 frontend 挪 RAM，但 worker 的 7G 是給 4.29 小時的音檔、frontend 的 3G 是給 600 MB 的上傳，挪了就要降低上限；或加大 WSL2，代價是吃掉 Windows 和 Ollama 能用的 RAM。""")

m3 = new_slide("換模型：chunk 長度被 qwen 卡住")
text(m3, 0.8, 1.22, 8.4, 0.3, [("限制 C 和 D：大 embedding 的長文本能力用不上", {"size": 10.5, "color": MUTED})])
for x, value, label, detail in ((0.8, "約 180 token", "現在每個 chunk", "400 字元內文 + 321 字元集名和摘要；15 個約 2,700 token"),
                                (5.1, "約 500 token", "每個 chunk 的上限", "(8192 − 提示詞和問題約 300 − 回答約 400) ÷ 15；扣掉集名和摘要，內文約 420 token")):
    box(m3, x, 1.6, 4.1, 1.12)
    text(m3, x + 0.1, 1.64, 3.9, 0.45, [[(value, {"bold": True, "size": 20, "color": DARK}), ("  " + label, {"size": 11, "color": MUTED})]])
    text(m3, x + 0.1, 2.12, 3.9, 0.58, [(detail, {"size": 10})])
text(m3, 0.8, 2.82, 8.4, 0.3, [("chunk 最多只能放大約 2.5 倍：bge-small 的 512 token 就讀得了，Harrier、Qwen3 的 32K 和 BGE-M3 的 8K 用不到",
                                {"bold": True, "size": 10.5, "color": DARK})])
head_row(table(m3, 0.8, 3.2, 8.4, [
    ["想讓 chunk 更長的做法", "撞到什麼"],
    ["提高 num_ctx（例如 16K）", "KV cache 顯存翻倍（推估 8K 約 1.2 GB → 16K 約 2.4 GB），和「提問優先、不溢出」衝突；8-bit KV cache 可抵銷一半"],
    ["拿掉前後段視窗（⑤），或前 5 名減成前 3 名", "拆掉 V4 已證實有效的部分，要重新評估"],
    ["只加長 chunk，其他不改", "被限制 C 擋在約 500 token；reranker base 讀到 512 就截掉，換 v2-m3 又回到 RAM 問題，延遲也增加"],
], col_w=[2.9, 5.5], size=10, head_size=10, row_h=0.5, bold_cols=(0,), left_cols=(0, 1)))
notes(m3, """限制 C 和 D 決定了 chunk 的長度。現在每個 chunk 是 400 字元的內文加上 321 字元的集名和摘要，約 180 token，15 個約 2,700 token，在 8K 裡還有空間。
上限是 8192 減掉提示詞和問題約 300、回答約 400，再除以 15，大約 500 token；集名和摘要也算在裡面，所以內文大約只能到 420 token。也就是 chunk 最多只能放大約 2.5 倍，bge-small 的 512 token 本來就讀得了，Harrier、Qwen3 的 32K 和 BGE-M3 的 8K 在這裡用不到。
想讓 chunk 更長，只有三條路，每一條都會撞到別的地方。提高 num_ctx，例如 16K，KV cache 的顯存會翻倍，推估從 1.2 GB 變 2.4 GB，和提問優先、不溢出的目標衝突，開 8-bit KV cache 可以抵銷一半。拿掉前後段視窗或把前 5 名減成前 3 名，等於拆掉 V4 已經證實有效的部分。只加長 chunk、其他不改，會被 qwen 的 context 擋在約 500 token，reranker base 讀到 512 就截掉，換 v2-m3 才讀得完，又回到上一頁的 RAM 問題，延遲也會增加。""")

m4 = new_slide("換模型：牽制關係")
text(m4, 0.8, 1.22, 8.4, 0.3, [("每一條想放寬的路，都會撞到另一條限制", {"size": 10.5, "color": MUTED})])
I1, I2 = "　　", "　　　　"
box(m4, 0.8, 1.6, 8.4, 1.35)
text(m4, 0.95, 1.65, 8.1, 1.28, [
    ("想用大 embedding 的長文本能力 → chunk 要加長", {"bold": True, "size": 11, "color": DARK}),
    (I1 + "✗ qwen num_ctx 8192 ÷ 15 個 chunk ≈ 500 token", {"size": 10, "color": RED}),
    (I2 + "→ 提高 num_ctx → KV cache 顯存增加 → 和「提問優先、不溢出」衝突", {"size": 10}),
    (I2 + "→ 減少視窗或前 5 名 → 拆掉 V4 證實有效的部分", {"size": 10}),
    (I1 + "✗ reranker base 只讀 512 token", {"size": 10, "color": RED}),
    (I2 + "→ 換 v2-m3 → web RAM +1.2 GB → embedding 只能留 bge-small；CPU 延遲增加", {"size": 10}),
], gap=1)
for x, head, lines in ((0.8, "想換大 embedding（Harrier）", ["→ web RAM +1.0 GB → reranker 只能留 base", "→ worker 改用 CPU 算 → 1.9 GB 的空間放得下"]),
                       (5.1, "想換大 reranker（v2-m3）", ["→ web RAM +1.2 GB → embedding 只能留 bge-small"])):
    box(m4, x, 3.12, 4.1, 0.85)
    text(m4, x + 0.15, 3.18, 3.8, 0.75, [(head, {"bold": True, "size": 11, "color": DARK})] + [(l, {"size": 10}) for l in lines], gap=2)
notes(m4, """把前面三頁串起來，就是這張牽制關係。
想用大 embedding 的長文本能力，chunk 就要加長，但會先撞到兩個地方。第一是 qwen 的 num_ctx 8192 除以 15 個 chunk，大約 500 token；要放寬就得提高 num_ctx，KV cache 的顯存增加，和提問優先、不溢出衝突，或者減少視窗、前 5 名，拆掉 V4 證實有效的部分。第二是 reranker base 只讀 512 token；換 v2-m3 就多用約 1.2 GB，embedding 只能留 bge-small，CPU 延遲也會增加。
想換大 embedding，例如 Harrier，web 多約 1.0 GB，reranker 只能留 base；worker 改用 CPU 算，1.9 GB 的空間放得下。
想換大 reranker v2-m3，web 多約 1.2 GB，embedding 只能留 bge-small。""")

m5 = new_slide("換模型：目前硬體只能二選一")
head_row(table(m5, 0.8, 1.4, 8.4, [
    ["方案", "換什麼", "chunk", "要驗證的"],
    ["甲", "reranker 換 v2-m3，embedding 留 bge-small", "維持約 180 token，或加長到 ≤ 500", "v2-m3 在 CPU 上的延遲；web 4G 夠不夠"],
    ["乙", "embedding 換 Harrier，reranker 留 base", "維持約 180 token，或加長到 ≤ 500（受 base 的 512 限制）", "Harrier 在 web 和 worker 的 RAM；入庫時間；要重建索引"],
], col_w=[0.7, 2.6, 2.3, 2.8], size=10.5, head_size=10.5, row_h=0.62, bold_cols=(0,), left_cols=(1, 2, 3)))
text(m5, 0.8, 3.15, 8.4, 1.9, [
    ("長文本不是可行的方向：除非放棄某一條已驗證的設計（V4 的視窗、提問優先的顯存目標），或升級硬體", {"bullet": True, "size": 11}),
    ("甲、乙分開做，一次只改一層，各自先凍結「必須顯著進步才換」的規則；甲不用重建索引，成本比較低，適合先做", {"bullet": True, "size": 11}),
    ("兩個都換要靠降精度或量化，會多出延遲和分數的變數，要另外評估", {"bullet": True, "size": 11}),
], gap=6)
notes(m5, """結論是，在目前的硬體下，實際只有二選一。
方案甲：reranker 換成 v2-m3，embedding 留 bge-small。chunk 可以維持約 180 token，或加長到 500 以內；要驗證的是 v2-m3 在 CPU 上的延遲，以及 web 調到 4G 夠不夠。
方案乙：embedding 換成 Harrier，reranker 留 base。chunk 同樣可以維持或加長到 500 以內，但受 base 只讀 512 token 的限制；要驗證 Harrier 在 web 和 worker 的 RAM、入庫時間，而且要重建索引。
長文本不是可行的方向，除非放棄某一條已經驗證的設計，例如 V4 的前後段視窗，或提問優先的顯存目標，不然就是升級硬體。
甲和乙要分開做，一次只改一層，各自先凍結必須顯著進步才換的規則。甲不用重建索引，成本比較低，適合先做。兩個都換的話，要靠降低精度或量化，會多出延遲和分數的變數，要另外評估。""")

ids = list(sld)
anchor = new_id  # the "retrieval_opt 更多點子" slide, placed after 55 above
for el in reversed(ids[-5:]):
    sld.remove(el)
    anchor.addnext(el)

final = list(prs.slides)
assert len(final) == N0 + 8
want = {6: "系統架構設計 1–2", 7: "系統架構設計 3：切開同步", 8: "系統架構設計 4a", 9: "系統架構設計 4b", 10: "系統架構設計 5：先實測", 18: "優化階段", 22: "ASR_opt 的拒答：baseline 與三個變體", 27: "retrieval_opt：先找出",
        43: "系統實測：上傳期間提問的延遲", 44: "改進方向 1", 45: "改進方向 2", 57: "驗證：摘要要配上 reranker",
        58: "retrieval_opt 更多點子", 59: "換模型的前提", 60: "換模型：RAM 只夠換一個", 61: "換模型：chunk 長度",
        62: "換模型：牽制關係", 63: "換模型：目前硬體只能二選一"}
for n, t in want.items():
    assert title_of(final[n - 1]).startswith(t), (n, title_of(final[n - 1]))
for n in (9, 10, 11, 12, 20, 22, 23, 24, 25, 26, 27, 28, 43, 44, 45, 58, 59, 60, 61, 62, 63):
    assert len(final[n - 1].notes_slide.notes_text_frame.text.strip()) > 20, n
prs.save(OUT)
print(f"saved {OUT}: {len(prs.slides)} slides (was {N0})")
