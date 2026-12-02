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



# ---------------------------------------------------------------- v11: a worked example (q24) before 「陳述拆多細」
EMU = 914400


def title_of(s):
    return next(sh for sh in s.shapes if sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05).text_frame.text.strip()


S = list(prs.slides)
assert len(S) == 158, len(S)
assert title_of(S[46]) == "Answer Correctness 怎麼算", title_of(S[46])
assert title_of(S[47]) == "陳述拆多細，由 judge 自己決定", title_of(S[47])

# ---- slide 47: show the whole RAGAS example (question, answer, ground truth), not only the question.
# Text from ragas 0.4.4 metrics/_answer_correctness.py (QuestionAnswerGroundTruth example).
ac = S[46]
ex = next(sh for sh in ac.shapes if sh.has_text_frame and sh.text_frame.text.startswith("RAGAS prompt 的範例"))
ex._element.getparent().remove(ex._element)
tbl = next(sh for sh in ac.shapes if sh.has_table)
bul = next(sh for sh in ac.shapes if sh.has_text_frame and sh.text_frame.text.startswith("judge 把回答拆成"))
panel = [sh for sh in ac.shapes if abs(sh.left / EMU - 6.1) < 0.05 or abs(sh.left / EMU - 6.22) < 0.05]
assert len(panel) == 2, len(panel)
box(ac, 0.8, 1.56, 8.4, 1.06, fill=ROW_ALT, line=None)
text(ac, 0.9, 1.59, 8.2, 1.0, [
    ("RAGAS prompt 內建的範例（原文英文）", {"size": 9.5, "color": MUTED}),
    [("問題　", {"bold": True, "color": DARK}), ("太陽靠什麼產生能量？主要功能是什麼？", {})],
    [("LLM 的回答　", {"bold": True, "color": DARK}),
     ("太陽靠核分裂產生能量，就像地球上的核反應爐。太陽的主要功能是為太陽系提供光。", {})],
    [("標準答案　", {"bold": True, "color": DARK}),
     ("太陽靠核融合產生能量，氫原子融合成氦。核心的融合過程釋放巨大的能量。這些能量提供熱和光，"
      "是地球生命所需。陽光在地球的氣候系統中扮演關鍵角色。陽光驅動天氣和洋流。", {})],
], size=10, gap=1)
tbl.top = Inches(2.7)
for r in tbl.table.rows:
    r.height = Inches(0.3)
bul.top = Inches(4.08)
for sh in panel:
    sh.top = Inches(2.7) + (sh.top - Inches(1.62))
    sh.height = Inches(2.42) if sh.left < Inches(6.15) else Inches(2.3)
ptext = next(sh for sh in panel if sh.text_frame.text.startswith("實際計算"))
for p in ptext.text_frame.paragraphs:
    p.space_after = Pt(5)
    p.space_before = Pt(0)
    for r in p.runs:
        if r.font.size:
            r.font.size = Pt(round(r.font.size.pt * 0.88, 1))
rep_n0 = "這是 RAGAS prompt 裡的範例：問太陽的能量來源和功能。"
nt = ac.notes_slide.notes_text_frame
hit = [r for p in nt.paragraphs for r in p.runs if rep_n0 in r.text]
assert len(hit) == 1, len(hit)
hit[0].text = hit[0].text.replace(rep_n0, (
    "這是 RAGAS prompt 裡的範例。問題是：太陽靠什麼產生能量，主要功能是什麼。"
    "LLM 的回答是：太陽靠核分裂，像地球上的核反應爐，主要功能是為太陽系提供光。"
    "標準答案是：太陽靠核融合，氫融合成氦，釋放巨大能量，提供熱和光，影響氣候，也驅動天氣和洋流。"
    "judge 把回答拆成 2 條、標準答案拆成 5 條。"))

# q24, judge replies cached for V3 and V4 (gpt-oss-120b, temperature 0); both answers: 2 TP, 1 FP
ns = new_slide("實例：標準答案拆 3 條或 5 條")
text(ns, 0.8, 1.2, 8.4, 0.45, [[
    ("問題（q24）　", {"bold": True, "color": DARK}),
    ("Renaissance Technologies 跟 Citadel、D. E. Shaw、Two Sigma、Jane Street 一樣有頂尖人才、資料和基礎設施，"
     "是哪 3 件互相關聯的事讓它與眾不同？", {}),
]], size=10.5)
box(ns, 0.8, 1.68, 8.4, 0.52, fill=ROW_ALT, line=None)
text(ns, 0.9, 1.71, 8.2, 0.48, [[
    ("標準答案　", {"bold": True, "color": DARK}),
    ("① 大家一起改同一個模型　② 超小團隊、彼此認識，任何人對模型的貢獻大家都受益　"
     "③ LPGP 架構，績效分成很高，新舊員工都有對的誘因", {}),
]], size=10.5)

TP = ("　TP", {"bold": True, "color": GREEN})
FP = ("　FP", {"bold": True, "color": RED})


def run_card(x, head, answers, split, split_note, fn, recall, f1, sim, ac):
    box(ns, x, 2.3, 3.05, 2.75)
    lines = [
        (head, {"bold": True, "size": 12, "color": DARK}),
        ("qwen 的回答", {"bold": True, "size": 9.5, "color": MUTED}),
        *[[(a, {}), mark] for a, mark in answers],
        [("judge 把標準答案拆成 ", {"bold": True}), (split, {"bold": True, "color": RED})],
        (split_note, {"size": 9.5, "color": MUTED}),
        f"precision = 2 ÷ (2 + 1) = 66.7%",
        f"recall = 2 ÷ (2 + {fn}) = {recall}",
        f"事實 F1 = {f1}；語意相似度 = {sim}",
        [("AC = ", {"bold": True, "size": 13, "color": DARK}), (ac, {"bold": True, "size": 13, "color": DARK})],
    ]
    text(ns, x + 0.12, 2.36, 2.85, 2.65, lines, size=10, gap=2)


run_card(0.8, "V3 那一次", [("① 聰明人合作、不互相競爭", TP), ("② 團隊小，每人分到的影響更大", TP),
                          ("③ Medallion 基金是價值轉移機制", FP)],
         "5 條", "②、③ 各拆 2 條；FN = 5（全判漏掉）", 5, "28.6%", "40.0%", "69.1%", "47.3%")
run_card(3.97, "V4 那一次", [("① 找最聰明的人合作、不競爭", TP), ("② 團隊小得誇張、年資很長", TP),
                           ("③ 員工逐步轉成 LP", FP)],
         "3 條", "一點一條；FN = 2（①、③ 判漏掉）", 2, "50.0%", "57.1%", "65.6%", "59.3%")

box(ns, 7.14, 2.3, 2.06, 2.75, fill=YELLOW_SOFT, line=None)
text(ns, 7.24, 2.38, 1.88, 2.62, [
    ("看出什麼", {"bold": True, "size": 12, "color": DARK}),
    "兩次回答都是 2 條 TP、1 條 FP，標準答案一字不差",
    [("AC 卻差 12.0 個百分點", {"bold": True, "color": RED})],
    "差在 judge：拆成 5 條，分母變大，recall 從 50.0% 掉到 28.6%",
    ("所以只看 70 題的成對平均和信賴區間，不拿單題分數下結論", {"bold": True}),
], size=10, gap=5)
footnote(ns, "AC = 0.75 × 事實 F1 ＋ 0.25 × 語意相似度（第 47 頁）。原文是英文，這裡是中文摘要。")
notes(ns, """上一頁講了 AC 的公式，這頁用一題真的資料，說明拆陳述會怎麼影響分數。
題目是 q24：Renaissance Technologies 跟其他頂尖的量化基金比，哪三件事讓它與眾不同。標準答案是三點：第一，大家一起改同一個模型；第二，超小團隊，彼此認識，任何人的貢獻大家都受益；第三，LPGP 架構和很高的績效分成。
V3 和 V4 兩次執行，qwen 的回答內容幾乎一樣：都答對合作和小團隊這兩點，第三點都講錯，所以都是 2 條 TP、1 條 FP，precision 都是 66.7%。
差別在 judge 怎麼拆標準答案。V3 那次拆成 5 條，第二點和第三點各拆成兩條，而且 5 條都判成沒答到；V4 那次一點一條，拆成 3 條，判 2 條沒答到。recall 一個是 2 除以 7，28.6%；一個是 2 除以 4，50%。事實 F1 從 40% 變成 57.1%，乘上 0.75 之後，AC 差了 12 個百分點。語意相似度反而是 V3 稍微高一點。
所以單一題的分數會因為 judge 的拆法跳動。我們的做法是固定 judge、快取回覆，只看 70 題的成對平均和信賴區間，不拿單題分數下結論。下一頁看這種情況有多常發生。""")

sld = prs.slides._sldIdLst
el = list(sld)[-1]
sld.remove(el)
list(sld)[46].addnext(el)
S2 = list(prs.slides)
assert len(S2) == 159, len(S2)


def rep_n(s, old, new, n):
    """Replace `old` in every paragraph of the slide's shapes, table cells and notes; exactly `n` must hold it."""
    frames = [sh.text_frame for sh in s.shapes if sh.has_text_frame] + [s.notes_slide.notes_text_frame]
    for sh in s.shapes:
        if sh.has_table:
            frames += [c.text_frame for r in sh.table.rows for c in r.cells]
    hits = 0
    for tf in frames:
        for p in tf.paragraphs:
            joined = "".join(r.text for r in p.runs)
            if old not in joined:
                continue
            hits += joined.count(old)
            one = next((r for r in p.runs if old in r.text), None)
            if one is not None:
                one.text = one.text.replace(old, new)
            else:
                p.runs[0].text = joined.replace(old, new)
                for r in p.runs[1:]:
                    r.text = ""
    assert hits == n, (old, hits)


# the frequency slide (now 49) points back at the example
st = S2[48]
rep_n(st, "例：q01「December 9,2020 at $68 per share」", "例：q01 的標準答案「December 9,2020 at $68 per share」", 1)
rep_n(st, "句數直接改變分母：同樣涵蓋 2 條，標準答案拆成 3 條時 recall = 66.7%，拆成 5 條時只有 40.0%",
      "句數直接改變分母：上一頁的 q24，拆成 3 條時 recall 50.0%，拆成 5 條時只剩 28.6%", 1)
rep_n(st, "最後要強調一點：", "上一頁看了一題的例子，這頁看這種情況多常發生。", 1)

# page references after slide 47 move by one
rep_n(S2[35], "第 57–58 頁", "第 58–59 頁", 1)
rep_n(S2[35], "第 57、58 頁", "第 58、59 頁", 1)
rep_n(S2[57], "第 56 頁", "第 57 頁", 3)
for n, want in ((47, "Answer Correctness 怎麼算"), (48, "實例：標準答案拆 3 條或 5 條"),
                (49, "陳述拆多細，由 judge 自己決定"), (56, "系統實測：上傳與提問的時間"),
                (57, "系統實測：上傳期間提問的延遲"), (58, "改進方向 1：提問為什麼慢，先從模型下手"),
                (59, "改進方向 2：系統設計，提問優先")):
    assert title_of(S2[n - 1]) == want, (n, title_of(S2[n - 1]))

# ---- replace 「刪廣告偵測器的三個版本」 (slide 53) with 「為什麼 70 題不夠」
# Worked example: V2 vs baseline, Context Recall. Per-question difference (V2 − baseline), 70 questions:
# +100 ×9, +50 ×2, 0 ×52, −33.3 ×1, −50 ×2, −100 ×4; sum 466.7, mean 6.67, SD 44.72; SE 5.35; half-width 10.48;
# interval [−3.8, +17.1] (= the question bootstrap); episode bootstrap [−6.7, +19.1]. Other comparisons: SD 30.0–46.0,
# so 1.96 × SD ÷ √70 = 7.0–10.8; episode-bootstrap half-widths 6.2–12.9 (eval/acqpod/stats.py).
assert title_of(S2[52]) == "刪廣告偵測器的三個版本", title_of(S2[52])
ws = new_slide("為什麼 70 題不夠")
text(ws, 0.8, 1.22, 8.4, 0.3, [("用 V2 對 baseline 的 Context Recall 算一次（單位：個百分點）",
                               {"size": 11, "color": MUTED})])
B = {"bold": True, "color": DARK}
card(ws, 0.8, 1.6, 2.75, 2.85, "每題的差", [
    "V2 減 baseline，70 題：",
    "+100：9 題　+50：2 題",
    "0：52 題",
    "−33.3：1 題　−50：2 題",
    "−100：4 題",
    ("平均 = 466.7 ÷ 70 = +6.7", B),
    ("一題從 0 變 100，平均動 100 ÷ 70 = 1.4", B),
], num="1", size=10)
card(ws, 3.65, 1.6, 2.75, 2.85, "區間多寬", [
    "標準差 SD = 44.7",
    "（大多是 0，少數是 ±100，很分散）",
    "標準誤 = SD ÷ √70 = 44.7 ÷ 8.37 = 5.35",
    "95% 半寬 = 1.96 × 5.35 = 10.5",
    ("區間 = 6.7 ± 10.5 = [−3.8, +17.1]", B),
    "其他比較的 SD 是 30～46，半寬 7～11；同一集會一起動，以集數重抽是 6～13",
], num="2", size=10)
card(ws, 6.5, 1.6, 2.7, 2.85, "為什麼不夠", [
    ("+6.7 < 10.5，區間跨過 0：分不出是進步還是運氣", B),
    "要看出 5 個百分點，半寬要 ≤ 5：",
    "n = (1.96 × 44.7 ÷ 5)² ≈ 307 題",
    "半寬和 √n 成反比：題數變 4 倍，區間才縮一半",
], num="3", size=10)
box(ws, 0.8, 4.56, 8.4, 0.5, fill=YELLOW_SOFT, line=None)
text(ws, 0.95, 4.6, 8.1, 0.42, [("70 題時，進步要超過約 10 個百分點才看得出來；我們多數的改動都在 10 個百分點以內",
                                 {"bold": True, "size": 11, "color": DARK})], anchor=MSO_ANCHOR.MIDDLE)
notes(ws, """補充：前面一直說某些差異不顯著，這頁用 V2 對 baseline 的 Context Recall 實際算一次，說明為什麼 70 題不夠。
第一步，每題算 V2 減 baseline。CR 幾乎只有 0 或 100，所以差值大多是 0 或正負 100：9 題加 100，2 題加 50，52 題不變，1 題減 33.3，2 題減 50，4 題減 100。加起來 466.7，除以 70，平均多 6.7 個百分點。因為平均是除以 70，一題從 0 變 100，平均就動 100 除以 70，1.4 個百分點。
第二步，算區間。這 70 個差值的標準差是 44.7，因為大部分是 0、少數是正負 100，非常分散。平均數的標準誤是標準差除以根號 70，44.7 除以 8.37，等於 5.35。95% 信賴區間的半寬是 1.96 乘 5.35，等於 10.5。所以區間是 6.7 加減 10.5，從負 3.8 到正 17.1，跟 bootstrap 算出來的一樣。其他比較的標準差在 30 到 46 之間，半寬就是 7 到 11；如果考慮同一集的題目會一起變動、以集數重抽，半寬是 6 到 13。
第三步，結論。平均多 6.7，比半寬 10.5 小，區間跨過 0，所以分不出是真的進步還是運氣，這叫不顯著，不代表沒有效果。如果要看得出 5 個百分點的進步，半寬要小於 5，題數要 1.96 乘 44.7 除以 5 的平方，大約 307 題。半寬跟根號 n 成反比，題數要變 4 倍，區間才縮一半。
所以 70 題只看得出大約 10 個百分點以上的進步。下一步如果要繼續優化，要先擴充題目，或只比較大的改動，並且事前決定看哪個指標。""")
sld = prs.slides._sldIdLst
el = list(sld)[-1]
sld.remove(el)
old = list(sld)[52]
old.addprevious(el)
prs.part.drop_rel(old.rId)
sld.remove(old)
S3 = list(prs.slides)
assert len(S3) == 159, len(S3)
assert title_of(S3[52]) == "為什麼 70 題不夠", title_of(S3[52])
assert not any(title_of(s) == "刪廣告偵測器的三個版本" for s in S3 if any(
    sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05 for sh in s.shapes))

prs.save(OUT)
print("saved", OUT)
