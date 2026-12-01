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


# ---------------------------------------------------------------- v7: the user's v6, design slides 6–11 as one chain, limits moved to deployment
from copy import deepcopy

EMU = 914400
S = list(prs.slides)
sl = lambda n: S[n - 1]  # numbering of the user's v6


def title_box(s):
    return next(sh for sh in s.shapes if sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05 and abs(sh.left / EMU - 0.79) < 0.05)


def title_of(s):
    return title_box(s).text_frame.text.strip()


expect = {5: "開發方法：SDD + TDD", 6: "系統架構設計 1：需求與硬體預算", 7: "ASR 選型 1：排行榜初選", 8: "ASR 選型 2：實測",
          9: "RAG 元件選型", 10: "系統架構設計 2：先實測，再決定放哪裡", 11: "系統架構設計 3：切開同步和非同步路徑",
          12: "系統架構設計 4：輸入與記憶體上限", 13: "API：上傳與入庫", 17: "評估指標 2：RAGAS",
          36: "retrieval_opt 結論：選擇 V4", 37: "結論"}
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
    ps = tf.paragraphs
    for p in ps[len(lines):]:
        p._p.getparent().remove(p._p)
    while len(tf.paragraphs) < len(lines):
        tf.paragraphs[-1]._p.addnext(deepcopy(src))
    for p, line in zip(tf.paragraphs, lines):
        texts = [line] if isinstance(line, str) else line
        runs = p.runs
        for i, r in enumerate(runs):
            r.text = texts[i] if i < len(texts) else ""


def tbl(s):
    return next(sh for sh in s.shapes if sh.has_table).table


def badge_num(s, old, new):
    sh = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip() == old and sh.width / EMU < 0.4)
    sh.text_frame.paragraphs[0].runs[0].text = new


def note_add(s, para):
    tf = s.notes_slide.notes_text_frame
    tf.paragraphs[-1]._p.addnext(deepcopy(tf.paragraphs[-1]._p))
    runs = tf.paragraphs[-1].runs
    runs[0].text = para
    for r in runs[1:]:
        r.text = ""


def shift(s, dy, below):
    for sh in s.shapes:
        if sh.top / EMU >= below and sh.top / EMU < 5.1:
            sh.top = int(sh.top + Inches(dy))


STEPS = ["需求", "硬體預算", "選模型", "實測配置", "同步／非同步"]


def tracker(s, current):
    """Five chips above the title; current steps yellow, finished steps soft yellow, later steps grey."""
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


# ---- 5: test count (309 passed in Docker, 2026-12-01)
s = sl(5)
num = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip() == "294")
num.text_frame.paragraphs[0].runs[0].text = "309"
rep(s, "目前 294 個測試", "目前 309 個測試")

# ---- 6: steps 1–2; the maximum input moves to deployment (the dataset is not introduced yet)
s = sl(6)
set_title(s, "系統架構設計 1–2：需求與硬體預算")
tracker(s, {1, 2})
t = tbl(s)
assert t.cell(3, 0).text_frame.text.startswith("輸入最大多少")
t._tbl.remove(t._tbl.tr_lst[3])
shift(s, -0.27, 3.2)
rep(s, "模型只能在本機跑，硬體預算固定", "模型只能在本機跑，硬體預算固定 → 第 3 步在預算內選模型")
rep(s, "最長的一集是 4.29 小時，決定了時長上限。", "")
rep(s, "系統架構設計我分成幾步，每一步都從約束推出設定。",
    "系統架構設計我分成五步，上面的進度條標出現在在哪一步；每一步都從前一步的約束推出設定。輸入和記憶體的上限要等專案做完、部署時才設，放在後面講。")
rep(s, "另外 Ollama 跑在 Windows 上，不佔 WSL2 的額度。",
    "另外 Ollama 跑在 Windows 上，不佔 WSL2 的額度。預算定了，第三步就在這個預算裡選模型。")

# ---- 7, 8: step 3, ASR
s = sl(7)
set_title(s, "系統架構設計 3a：ASR 排行榜初選")
tracker(s, {3})
rep(s, "支援英語、符合硬體限制（RTX 5060 8GB）、WER 低優先、穩定度高",
    "支援英語、放得進第 2 步的顯存預算（約 7.4–7.8 GB）、WER 低優先、穩定度高")
rep(s, "ASR 模型先從 Hugging Face 的 Open ASR Leaderboard 初選",
    "第三步是在預算裡選模型，先選最關鍵的 ASR。ASR 模型先從 Hugging Face 的 Open ASR Leaderboard 初選")
rep(s, "8GB 顯卡跑得動", "放得進第二步算出的約 7.4 到 7.8 GB 顯存")

s = sl(8)
set_title(s, "系統架構設計 3b：ASR 實測")
tracker(s, {3})
sel_box = next(sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top / EMU - 4.40) < 0.05)
sel_txt = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.startswith("選擇："))
sel_box.width, sel_box.height = Inches(8.4), Inches(0.66)
sel_txt.width, sel_txt.height = Inches(8.2), Inches(0.6)
set_lines(sel_txt.text_frame, [["選擇：", "openai/whisper-large-v3-turbo（產品用 faster-whisper 版本）"],
                               ["依據：", "WER 最低、專有名詞最準、顯存最省；parakeet 峰值 7.6 GB，貼著第 2 步的可用顯存"]])
rep(s, "parakeet 最快，但 WER 和顯存都比較差。",
    "parakeet 最快，但 WER 比較差，而且峰值顯存 7,746 MiB，已經貼著第二步算出的可用顯存，沒有餘裕。")

# ---- 9 is deleted below; its judge row goes to 17, the other models' reasons to 10's notes
s9 = sl(9)

# ---- 10: step 4, with a measured embedding row and a separate BM25 row (measured 2026-12-01)
s = sl(10)
tracker(s, {4})
badge_num(s, "3", "4")
rep(s, "系統架構設計 2：先實測，再決定放哪裡", "系統架構設計 4：先實測，再決定放哪裡")
rep(s, "資源實測與裝置配置", "實測選出的模型，決定放 GPU 還是 CPU")
t = tbl(s)
t._tbl.tr_lst[4].addnext(deepcopy(t._tbl.tr_lst[4]))
set_lines(t.cell(2, 1).text_frame, ["顯存：常駐 2.3 GB，轉錄中 2.6–3.2 GB（推算）；RAM：0.2 + 每小時 1.06 GB"])
for c, v in enumerate(["embedding", "提問 RAM 0.6 GB；入庫顯存 0.3 GB", "固定", "CPU／GPU",
                       "提問在 web（CPU）；入庫在 worker，自動用 GPU"]):
    set_lines(t.cell(4, c).text_frame, [v])
for c, v in enumerate(["BM25", "RAM 增加 < 1 MiB", "固定", "CPU", "只有斷詞和 hash"]):
    set_lines(t.cell(5, c).text_frame, [v])
for sh in s.shapes:  # the two boxes under the table: 0.25 lower, 0.15 shorter
    y = sh.top / EMU
    if 3.8 <= y < 5.1:
        sh.top = int(sh.top + Inches(0.25))
        if sh.shape_type == 1:
            sh.height = Inches(1.0)
        elif y > 4.1:
            sh.height = Inches(0.66)
rep(s, "（符合需求 1）", "（符合第 1 步的需求）")
rep(s, "這個斜率決定了第 5 步的時長上限和 worker 記憶體上限", "這個斜率決定部署時的時長上限和 worker 記憶體上限")
rep(s, "第三步，先實測每個元件，再決定它放 GPU 還是 CPU。",
    "第四步，把選出的模型逐一實測，再決定它放 GPU 還是 CPU。ASR 前面講過，這頁一起交代其他模型為什麼選它。")
rep(s, "reranker 和 embedding 放 CPU，reranker 每題 1.32 秒，在 2 秒門檻內，也不和 qwen 搶顯卡。",
    "reranker 放 CPU，每題 1.32 秒，在 2 秒門檻內，也不和 qwen 搶顯卡。")
rep(s, "而這個斜率決定了後面的上限。", "而這個斜率決定了部署時的上限。")
for para in [
    "LLM 選 qwen3:8b：量化後 5.23 GB，要和 turbo 輪流用 8 GB 顯卡，8B 是放得下的最大尺寸，14B 量化後約 9 GB 就放不下了；用 Ollama 在本機跑，資料不出本機。代價是 8B 比較保守，用詞稍有不同就拒答，這是後面拒答分析看到的問題。",
    "embedding 用 bge-small 英文版，因為資料是英文 podcast。我實測了它：提問時在 web 容器的 CPU 上算，載入加運算 RAM 約 0.6 GB，一題 14 毫秒；上傳入庫時在 worker 容器，程式沒指定裝置，sentence-transformers 看得到 GPU 就用 GPU，顯存峰值約 0.3 GB，241 個 chunk 0.4 秒。",
    "BM25 用 FastEmbed 算，只有斷詞、詞幹和 hash，不是神經網路，RAM 增加量不到 1 MiB，量不出來。",
    "reranker 是 cross-encoder，把問題和 chunk 一起讀，比單純比向量準；它讓 Context Recall 顯著提升 8.6 個百分點。",
]:
    note_add(s, para)

# ---- 11: step 5; Qdrant replaces the per-episode summary (the summary only exists after V4 is chosen)
s = sl(11)
tracker(s, {5})
badge_num(s, "4", "5")
rep(s, "系統架構設計 3：切開同步和非同步路徑", "系統架構設計 5：切開同步和非同步路徑")
rep(s, "背景處理 → 轉錄、切塊、寫摘要都放這裡", "背景處理 → 轉錄、切塊、算向量都放這裡")
t = tbl(s)
assert t.cell(4, 0).text_frame.text.startswith("每集摘要")
set_lines(t.cell(4, 0).text_frame, ["Qdrant 用 server 模式，獨立一個容器"])
set_lines(t.cell(4, 1).text_frame, ["web 和 worker 兩個程序要同時讀寫同一個索引；原生支援 dense + BM25 混合檢索和伺服器端 RRF"])
set_lines(t.cell(2, 1).text_frame, ["第 4 步：8 GB 顯卡一次只承受一個 turbo"])
rep(s, "第四步才輪到大家熟悉的架構元件", "第五步才輪到大家熟悉的架構元件")
rep(s, "每集的摘要在上傳時就用 qwen 寫好存進索引，提問時不用再多呼叫 LLM，所以摘要不會讓提問變慢。",
    "向量庫選 Qdrant，用 server 模式獨立一個容器，因為 web 和 worker 兩個程序要同時讀寫同一個索引；它也原生支援 dense 加 BM25 的混合檢索，在伺服器端做 RRF 融合。")

# ---- 12 → deployment, placed after 結論: the input maximum and the limits are set once V4 is chosen
s = sl(12)
set_title(s, "部署：輸入與記憶體上限")
badge_num(s, "5", "1")
badge_num(s, "6", "2")
rep(s, "最長一集 4.29 小時；worker RAM 高峰", "評估資料最長一集 4.29 小時（Acquired 27 集）；worker RAM 高峰")
rep(s, "第五步，從目前的情況推導輸入上限，把會跟著輸入成長的東西關起來。最長一集是 4.29 小時，",
    "專案做完、選定 V4 之後才部署，這時才設上限，把會跟著輸入成長的東西關起來。先問輸入最大多少：評估資料 Acquired 的 27 集裡，最長一集是 4.29 小時；")
rep(s, "第六步把每個容器的上限算出來", "接著把每個容器的上限算出來")

# ---- 17: the judge model's reasons, from the deleted slide 9
s = sl(17)
jb = next(sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top / EMU - 4.15) < 0.05 and sh.left / EMU < 1)
jt = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.startswith("judge 設定"))
db = next(sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top / EMU - 4.15) < 0.05 and sh.left / EMU > 4)
dt = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.startswith("派發與評分時間"))
for sh in (jb, jt, db, dt):
    sh.top = int(Inches(4.12))
jb.width, jb.height = Inches(5.25), Inches(1.0)
jt.width, jt.height = Inches(5.05), Inches(0.98)
db.left, db.width, db.height = Inches(6.2), Inches(3.0), Inches(1.0)
dt.left, dt.width, dt.height = Inches(6.3), Inches(2.85), Inches(0.98)
set_lines(jt.text_frame, ["judge：Groq 上的 gpt-oss-120b",
                          "為什麼選它：比被評的 8B 強很多、又是不同家族，不偏袒自己；117B 的 MoE 每次只用 5.1B，快又便宜（每百萬 tokens 輸入 0.15、輸出 0.6 美元）",
                          "設定：temperature 0、top_p 0.1、reasoning_effort low、max_tokens 4096",
                          "代價：只在評估時用外部 API；MoE 重跑有雜訊"], clone=1)
for p in jt.text_frame.paragraphs[1:]:
    for r in p.runs:
        r.font.size = Pt(9)
for p in dt.text_frame.paragraphs[1:]:
    for r in p.runs:
        r.font.size = Pt(9)
rep(s, "下面是評分的設定。judge 是 Groq 上的 gpt-oss-120b，和被評的 qwen 是不同的模型；",
    "下面是評分的設定。judge 是 Groq 上的 gpt-oss-120b。它要比被評的模型強很多，而且不能是同一家族，避免偏袒自己；120B 在本機跑不動，所以用 Groq 的 API，這也是整個專案唯一用外部 API 的地方。gpt-oss-120b 是 MoE，每次只啟用約 50 億參數，所以又快又便宜；")

# ---- order: delete 9, move 12 after 結論
sld = prs.slides._sldIdLst
ids = list(sld)
el9, el12, el_end = ids[8], ids[11], ids[36]
prs.part.drop_rel(el9.rId)
sld.remove(el9)
sld.remove(el12)
el_end.addnext(el12)

final = list(prs.slides)
want = {6: "系統架構設計 1–2", 7: "系統架構設計 3a", 8: "系統架構設計 3b", 9: "系統架構設計 4", 10: "系統架構設計 5",
        11: "API：上傳與入庫", 15: "評估指標 2：RAGAS", 34: "retrieval_opt 結論", 35: "結論", 36: "部署：輸入與記憶體上限"}
for n, t in want.items():
    assert title_of(final[n - 1]).startswith(t), (n, title_of(final[n - 1]))
for s in final[5:10] + [final[35]]:
    assert len(s.notes_slide.notes_text_frame.text.strip()) > 20
prs.save(OUT)
print(f"saved {OUT}: {len(prs.slides)} slides (was {len(S)})")
