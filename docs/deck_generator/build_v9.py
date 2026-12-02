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



# ---------------------------------------------------------------- v9: conclusion slide on the user's hand-edited v8 (saved as v7)
from copy import deepcopy

EMU = 914400
S = list(prs.slides)
N0 = len(S)


def title_box(s):
    return next(sh for sh in s.shapes if sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05 and abs(sh.left / EMU - 0.79) < 0.05)


def title_of(s):
    return title_box(s).text_frame.text.strip()


assert N0 == 157, N0
assert title_of(S[34]).startswith("部署：輸入與記憶體上限"), title_of(S[34])
s = S[35]
assert title_of(s) == "結論", title_of(s)


def at(left, top):
    hits = [sh for sh in s.shapes if abs(sh.left / EMU - left) < 0.03 and abs(sh.top / EMU - top) < 0.03]
    assert len(hits) == 1, (left, top, len(hits))
    return hits[0]


def set_lines(tf, lines, size):
    src = deepcopy(tf.paragraphs[0]._p)
    for p in tf.paragraphs[1:]:
        p._p.getparent().remove(p._p)
    tf.paragraphs[0]._p.getparent().remove(tf.paragraphs[0]._p)
    for i, line in enumerate(lines):
        p = deepcopy(src)
        tf._txBody.append(p)
        para = tf.paragraphs[-1]
        for r in para.runs[1:]:
            r._r.getparent().remove(r._r)
        para.runs[0].text = line
        para.runs[0].font.size = Pt(size)
        para.space_after = Pt(4) if i < len(lines) - 1 else Pt(0)
        pPr = para._p.get_or_add_pPr()
        bu = pPr.find(qn("a:buSzPts"))
        if bu is not None:
            bu.set("val", str(int(size * 100)))


def place(sh, left, top, width=None, height=None):
    sh.left, sh.top = Inches(left), Inches(top)
    if width is not None:
        sh.width = Inches(width)
    if height is not None:
        sh.height = Inches(height)


# the two cards: card, number circle, heading, body
c1 = [at(0.80, 1.35), at(0.95, 1.49), at(1.40, 1.47), at(0.95, 1.95)]
c2 = [at(5.10, 1.35), at(5.25, 1.49), at(5.70, 1.47), at(5.25, 1.95)]
c3 = [deepcopy(sh._element) for sh in c2]
anchor = c2[-1]._element
for el in c3:
    anchor.addnext(el)
    anchor = el
c3 = [next(sh for sh in s.shapes if sh._element is el) for el in c3]

W, GAP, X0, TOP, H = 2.70, 0.15, 0.80, 1.30, 3.15
for k, card in enumerate((c1, c2, c3)):
    x = X0 + k * (W + GAP)
    place(card[0], x, TOP, W, H)
    place(card[1], x + 0.12, TOP + 0.12)
    place(card[2], x + 0.55, TOP + 0.10, W - 0.65)
    place(card[3], x + 0.10, TOP + 0.55, W - 0.20, H - 0.62)

c3[1].text_frame.paragraphs[0].runs[0].text = "3"
c2[2].text_frame.paragraphs[0].runs[0].text = "心得"
c3[2].text_frame.paragraphs[0].runs[0].text = "展望"
for r in c3[2].text_frame.paragraphs[0].runs[1:]:
    r.text = ""

set_lines(c1[3].text_frame, [
    "完整的地端語音 RAG：上傳、背景轉錄、混合檢索、reranker、本機 LLM",
    "可重現的評估管線：RAGAS + 成對 bootstrap，結果全部進 git",
    "retrieval_opt = V4：CP +14.5 個百分點、拒答 7 → 3",
], 11)
set_lines(c2[3].text_frame, [
    "SDD、TDD：先定規則、凍結資料，再實作",
    "看平均之前先看雜訊：1000 字元切段讓分數隨小改動洗牌",
    "平均變高不算數：成對 bootstrap 的 95% 信賴區間不含 0，才算顯著進步",
    "小進步會累積：單步不顯著，合起來可以顯著",
    "硬體有限時，記憶體照順序配：先定輸入上限，再實測各容器高峰，最後確認合計放得下",
], 10.5)
set_lines(c3[3].text_frame, [
    "ASR：優化策略仍須深入研究",
    "檢索：Context Precision 仍可提升，可換 embedding、reranker 或試更多檢索策略",
    "生成：Answer Correctness 仍待提升，下一步做 Generation 端優化",
    "延遲：提問優先的設計（第 44–45 頁）待實作與實測",
    "高併發：先實測能同時撐幾題，再評估 vLLM 等推論框架（需更多 GPU）",
], 10.5)

lim = at(0.80, 4.50)
place(lim, 0.80, 4.55)

NOTES = """總結分成三塊：成果、心得、展望。

成果有三個：一個完整、全部跑在本機的語音 RAG 系統；一套可重現的評估管線；以及評估選出的 retrieval_opt V4，Context Precision 顯著提升 14.5 個百分點，拒答從 7 題降到 3 題。

心得有五點。
第一，先定規則、凍結資料，再實作。
第二，看平均之前先看雜訊，1000 字元切段時分數會隨小改動洗牌。
第三，平均變高不代表真的進步：我用成對 bootstrap 算差值的 95% 信賴區間，區間不含 0 才算顯著。
第四，小進步會累積，單一步不顯著，合起來可以顯著。
第五，硬體有限時，記憶體要照順序配：先定輸入上限，再實測每個容器的高峰，最後確認加總放得進 WSL2 的額度，放不下就回頭降上限。

展望有五個方向。
ASR 的優化策略還要更深入研究。
檢索的 Context Precision 還能再提升，可以換 embedding、reranker，或試更多檢索策略；不過目前 RAM 只夠換其中一個，細節在補充頁。
生成端的 Answer Correctness 還有空間，下一步就是 Generation 端的優化。
延遲方面，我已經設計了提問優先的做法，在補充頁第 44、45 頁，還沒實作和實測。
高併發方面，要先實測現在能同時撐幾題，再評估 vLLM 這類推論框架，這需要更多 GPU。

限制是只有 70 題，小於大約 9 個百分點的差距測不出來；Context Recall 也沒有版本顯著進步。

70 題的限制只抓得到大約正負 9 個百分點以上的差距（大約推估）。
（信賴區間的半寬 ≈ 1.96 × 逐題差值的標準差 ÷ √題數。√70 ≈ 8.4。
以 V2 對 V1 的 CR 為例：7 題 +100、1 題 +50、1 題 −100、1 題 −50，其餘 0。平均 = (700 + 50 − 100 − 50) ÷ 70 ≈ 8.6。平方和 = 7 × 100² + 50² + 100² + 50² = 85,000。變異數 = (85,000 − 70 × 8.6²) ÷ (70 − 1) ≈ 1,157。標準差 = √1,157 ≈ 34。
信賴區間的半寬 ≈ 1.96 × 34 ÷ 8.4 ≈ ±8.0）"""
tf = s.notes_slide.notes_text_frame
lines = NOTES.split("\n")
src = deepcopy(tf.paragraphs[0]._p)
for p in list(tf.paragraphs):
    p._p.getparent().remove(p._p)
for line in lines:
    p = deepcopy(src)
    tf._txBody.append(p)
    para = tf.paragraphs[-1]
    for r in para.runs[1:]:
        r._r.getparent().remove(r._r)
    if para.runs:
        para.runs[0].text = line
    else:
        para.add_run().text = line

assert len(list(prs.slides)) == N0
prs.save(OUT)
print("saved", OUT)
