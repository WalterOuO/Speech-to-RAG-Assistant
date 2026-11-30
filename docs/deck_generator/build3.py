"""Rebuild slides 3-14 of the interview deck as the speech-RAG project section (python-pptx).

Keeps every slide outside 3-14 untouched; keeps the user's slides 3, 4, 5, 7, 8, 9 (new notes only);
replaces 6, 10-14 with new slides in the deck's own style (Arial, 30pt 3F4252 titles with the deck's
underline, grey master background, PHISON yellow accent). Step 4 slides are built from the result files
when they exist. Usage: python build.py original.pptx out.pptx /repo
"""
import copy
import re
import json
import math
import statistics
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

SRC, OUT, REPO = sys.argv[1], sys.argv[2], Path(sys.argv[3])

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
TEMPLATE = slides[5]  # slide 6: title box, title underline, slide number
_tmpl = {sh.name: sh for sh in TEMPLATE.shapes}
T_TITLE = next(sh for sh in TEMPLATE.shapes if sh.has_text_frame and sh.text_frame.text.strip() == "Evaluation")
T_LINE = next(sh for sh in TEMPLATE.shapes if sh.shape_type == 9)
T_NUM = next(sh for sh in TEMPLATE.shapes if sh.is_placeholder and sh.placeholder_format.idx == 12)


# ---------------------------------------------------------------- primitives
def new_slide(title: str):
    s = prs.slides.add_slide(prs.slide_layouts[0])
    for ph in list(s.placeholders):
        ph._element.getparent().remove(ph._element)
    tree = s.shapes._spTree
    for src in (T_NUM, T_TITLE, T_LINE):
        tree.append(copy.deepcopy(src._element))
    box = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip() == "Evaluation")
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


def diff_cell(v, ci=None):
    s = f"{v:+.3f}"
    if ci:
        s += f"\n[{ci[0]:+.3f}, {ci[1]:+.3f}]"
    return s


# ---------------------------------------------------------------- data
def load_rows(d):
    p = REPO / d / "ragas.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else None


def means(rows):
    out = {}
    for m in ("context_precision", "context_recall", "faithfulness", "answer_correctness"):
        v = [r[m] for r in rows if r.get(m) is not None and not (isinstance(r[m], float) and math.isnan(r[m]))]
        out[m] = statistics.mean(v)
    return out


def comp(path):
    p = REPO / path / "comparison.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


R4 = "eval/results/04-retrieval"
STEP4 = {v: load_rows(f"{R4}/rag/{v}") for v in ("v1", "v2", "v3", "v4")}
CV = REPO / R4 / "reports/cv/cv.json"
CV = json.loads(CV.read_text(encoding="utf-8")) if CV.exists() else None
LAT = REPO / R4 / "latency_bge-reranker-base.json"
LAT = json.loads(LAT.read_text(encoding="utf-8")) if LAT.exists() else None
BASE = load_rows("eval/results/02-baseline")
STEP4_DONE = CV is not None and all(STEP4.values())

made = {}  # name -> slide
# ---------------------------------------------------------------- project section (v3: retrieval_opt = V4)
PROJECT = "地端語音 RAG 問答系統"
old = {i + 1: s for i, s in enumerate(slides)}

# slide 2, [個人專案] point 1: the project's real stack
sh2 = next(sh for sh in old[2].shapes if sh.name == "Google Shape;83;p2")
paras2 = sh2.text_frame.paragraphs


def set_runs(p, texts):
    runs = list(p.runs)
    for r, t in zip(runs, texts):
        r.text = t
    for r in runs[len(texts):]:
        r._r.getparent().remove(r._r)


assert "地端RAG應用" in "".join(r.text for r in paras2[1].runs)
set_runs(paras2[1], [f"1. {PROJECT}"])
set_runs(paras2[2], ["後端: ", "FastAPI、Celery、Redis"])
set_runs(paras2[3], ["資料庫", ": Qdrant"])
set_runs(paras2[4], ["Service: faster-whisper"])
set_runs(paras2[5], ["模型架構:", " qwen3:8b on Ollama"])
set_runs(paras2[6], ["評估／部署:", " RAGAS、Docker"])

P = lambda v: f"{v:.1f}%"  # a score as a percentage

# 3 cover
made["p_cover"] = divider(PROJECT, kicker=["個人專案"], sub=["SDD + TDD 開發", "用評估數據決定每一個優化"], title_size=34)
notes(made["p_cover"], f"""第二部分是我的個人專案：{PROJECT}。
它把 podcast 音檔轉成可以用自然語言提問的知識庫，全部跑在本機。這個專案的重點不只是把系統做出來，而是用評估數據決定每一個優化要不要採用。""")

# 4 overview
s = new_slide("專案總覽")
text(s, 0.8, 1.3, 8.4, 0.5, [("上傳 podcast 音檔 → 自動轉錄、建索引 → 用自然語言提問，回答附上出處。全部跑在本機（RTX 5060 8GB）。",
                              {"size": 13})])
card(s, 0.8, 1.95, 2.7, 2.95, "系統", [(t, {"bullet": True}) for t in
     ["FastAPI + Streamlit", "Celery + Redis 背景轉錄", "faster-whisper ASR", "Qdrant 混合檢索", "qwen3:8b on Ollama"]], num="1", size=12)
card(s, 3.65, 1.95, 2.7, 2.95, "評估", [(t, {"bullet": True}) for t in
     ["Acquired podcast 27 集、70 題", "ASR：WER、專有名詞", "RAG：RAGAS 四個指標", "成對 bootstrap 判斷顯著"]], num="2", size=12)
box(s, 6.5, 1.95, 2.7, 2.95, fill=YELLOW_SOFT, line=None)
badge(s, 6.65, 2.09, "3")
text(s, 7.1, 2.07, 2.0, 0.42, [("成果", {"bold": True, "size": 14, "color": DARK})], anchor=MSO_ANCHOR.MIDDLE)
text(s, 6.65, 2.6, 2.45, 2.3, [
    ("retrieval_opt = V4", {"bold": True, "size": 12, "color": DARK}),
    ([("Context Precision ", {}), ("64.6% → 79.0%", {"bold": True})], {"size": 12}),
    ("+14.5 個百分點，唯一顯著的進步", {"size": 11, "color": MUTED}),
    ([("拒答 ", {}), ("7 → 3 題", {"bold": True})], {"size": 12}),
    ("ASR 優化測不到好處 → 保留原版", {"size": 11, "color": MUTED}),
], gap=4)
notes(s, """專案分三個面向。左邊是系統：前後端、背景轉錄、檢索和本機的 LLM。
中間是評估：用 Acquired podcast 的 27 集和 70 題問答，ASR 看錯字率和專有名詞，RAG 用 RAGAS 的四個指標，每個比較都用成對 bootstrap 判斷是不是真的進步。
右邊是成果：我做了兩階段的優化。ASR 逐字稿的優化測不到好處，所以保留原版；檢索的優化選出 V4，Context Precision 從 64.6% 提升到 79.0%，是唯一統計上顯著的進步，拒答也從 7 題降到 3 題。""")
made["overview"] = s

# 5 architecture: upload and indexing
s = new_slide("系統架構：上傳與建索引")
for i, (h, b) in enumerate([("使用者", "上傳音檔"), ("Streamlit", "前端 :8501"), ("FastAPI", "POST /upload\n:8002"),
                            ("Redis", "工作佇列 :6379"), ("Celery worker", "背景執行（GPU）")]):
    x = 0.8 + i * 1.72
    node(s, x, 1.4, 1.5, 0.9, h, b)
    if i < 4:
        arrow(s, x + 1.52, 1.85, x + 1.7, 1.85)
for i, (h, b, f) in enumerate([("Qdrant", "dense + sparse 向量\n:6333", WHITE),
                               ("向量化", "bge-small-en-v1.5（dense）\n+ BM25（sparse）", WHITE),
                               ("切段", "句子邊界 400 字元\n開頭加集名＋每集摘要", YELLOW_SOFT),
                               ("ASR", "faster-whisper large-v3-turbo\nVAD 切段、batch 16", WHITE)]):
    x = 0.8 + i * 2.17
    node(s, x, 2.75, 1.95, 1.05, h, b, fill=f)
    if i > 0:
        arrow(s, x - 0.02, 3.27, x - 0.2, 3.27)
arrow(s, 8.29, 2.32, 8.29, 2.73)
box(s, 0.8, 4.05, 8.4, 0.85, fill=WHITE)
text(s, 0.95, 4.1, 8.1, 0.8, [
    ([("每集摘要：", {"bold": True}), ("qwen 把逐字稿每 2,500 字摘成 3 句，再合併成 50 字以內，加在該集每個 chunk 開頭", {})], {}),
    ([("轉錄狀態：", {"bold": True}), ("存在 SQLite，前端用 GET /status/{檔名} 查進度", {})], {}),
    ([("黃色：", {"bold": True}), ("retrieval_opt（V4）改動的環節；原本是每 1000 字元切一刀", {})], {"color": MUTED}),
], size=11, gap=2)
notes(s, """這是上傳音檔的流程。使用者在 Streamlit 上傳音檔，FastAPI 把轉錄工作丟進 Redis 佇列後馬上回應，不讓使用者等。
Celery worker 在背景用 GPU 跑 faster-whisper 轉錄，用 VAD 在停頓處切段、批次處理。
逐字稿切成 chunk 之後，同時算 dense 向量和 BM25 的 sparse 向量，存進 Qdrant。
黃色是最後選出的 retrieval_opt 改動的地方：原本每 1000 字元切一刀，改成在句子邊界切 400 字元，每個 chunk 開頭加上集名和這一集的摘要。""")
made["arch_ingest"] = s

# 6 architecture: question answering
s = new_slide("系統架構：提問與回答")
for i, (h, b) in enumerate([("使用者", "輸入問題"), ("Streamlit", "前端"), ("FastAPI", "POST /ask"),
                            ("混合檢索", "dense + BM25\nRRF 融合"), ("Reranker", "CPU，20 個候選\n重排留 5 個")]):
    x = 0.8 + i * 1.72
    node(s, x, 1.4, 1.5, 0.9, h, b, fill=YELLOW_SOFT if i == 4 else WHITE)
    if i < 4:
        arrow(s, x + 1.52, 1.85, x + 1.7, 1.85)
for i, (h, b, f) in enumerate([("回傳前端", "answer + sources\n（檔名、chunk 編號）", WHITE),
                               ("qwen3:8b", "Ollama :11434\n只根據 context 回答", WHITE),
                               ("前後段視窗", "每個命中連前後\n各 1 段一起帶出", YELLOW_SOFT)]):
    x = 3.38 + i * 2.0
    node(s, x, 2.75, 1.8, 1.05, h, b, fill=f)
    if i > 0:
        arrow(s, x - 0.02, 3.27, x - 0.18, 3.27)
arrow(s, 8.28, 2.32, 8.28, 2.73)
box(s, 0.8, 2.75, 2.35, 1.05, fill=WHITE)
text(s, 0.9, 2.82, 2.2, 1.0, [("找不到就拒答", {"bold": True, "size": 11, "color": DARK}),
                              ("「The answer cannot be found in the documents.」", {"size": 10})], gap=2)
box(s, 0.8, 4.05, 8.4, 0.85, fill=WHITE)
text(s, 0.95, 4.1, 8.1, 0.8, [
    ([("全部在本機：", {"bold": True}), ("ASR、embedding、reranker、LLM 都不呼叫外部 API；只有評估時的 judge 用 Groq", {})], {}),
    ([("Reranker：", {"bold": True}), ("BAAI/bge-reranker-base，每題多約 1.3 秒，不和 qwen 搶 GPU", {})], {}),
    ([("黃色：", {"bold": True}), ("retrieval_opt（V4）新增的環節；原本混合檢索直接取前 5 名", {})], {"color": MUTED}),
], size=11, gap=2)
notes(s, """這是提問的流程。問題進來後先在 Qdrant 做混合檢索：dense 向量加 BM25，用 RRF 融合。
黃色是 retrieval_opt 新增的兩步：先取 20 個候選，用 CPU 上的 cross-encoder reranker 重排留 5 個；每個命中再連前後各一段一起帶出。
這些 chunk 交給 qwen3:8b，規定只能根據 context 回答，找不到就固定回「cannot be found」，最後連同出處回傳給前端。全部在本機跑，只有評估用的 judge 在 Groq 上。""")
made["arch_query"] = s

# 7 development method (unchanged content)
s = new_slide("開發方法：SDD + TDD")
for i, (h, b) in enumerate([("Spec", "需求、指標、採用規則\n實驗前寫死"), ("Plan", "拆成可測的 Task\n每個 Task 有介面"),
                            ("TDD", "先寫失敗的測試\nRED → GREEN"), ("Review", "全分支獨立審查\n修 Critical／Important"),
                            ("Decisions", "代做的決定寫進文件\n逐條給我審")]):
    x = 0.8 + i * 1.72
    box(s, x, 1.45, 1.5, 1.45, fill=WHITE)
    badge(s, x + 0.57, 1.25, str(i + 1))
    text(s, x + 0.05, 1.7, 1.4, 0.35, [(h, {"bold": True, "size": 14, "color": DARK})], align=PP_ALIGN.CENTER)
    text(s, x + 0.05, 2.08, 1.4, 0.8, [(b, {"size": 11})], align=PP_ALIGN.CENTER)
    if i < 4:
        arrow(s, x + 1.52, 2.17, x + 1.7, 2.17)
stat(s, 0.8, 3.3, 2.0, "294", "自動化測試，全部在 Docker 內跑")
stat(s, 2.95, 3.3, 2.0, "事前", "採用規則在看結果前寫進 spec")
stat(s, 5.1, 3.3, 2.0, "可追溯", "每個實驗結果都 commit 進 git")
stat(s, 7.25, 3.3, 2.0, "可重現", "LLM temperature 0、固定 seed")
notes(s, """開發流程是 Spec-Driven 加 Test-Driven。先寫 spec，把要量的指標和採用規則寫死；再拆成 plan，每個 task 先寫會失敗的測試，再寫實作讓它通過。
整個分支做完後由獨立的 reviewer 審查；執行中代做的決定會寫進文件讓我逐條審。目前 294 個測試，全部在 Docker 裡跑，所有實驗結果都 commit 進 git。""")
made["method"] = s

# 8 evaluation roadmap
s = new_slide("評估流程：一次只改一層")
for i, (name, sub, body, f) in enumerate([
        ("baseline", "產品原本的管線", "turbo ASR → 1000 字元切段 →\n混合檢索前 5 名 → qwen3:8b", WHITE),
        ("data_opt", "逐字稿優化", "轉錄提示、LLM 校正、刪廣告\n→ 結果：保留 baseline", WHITE),
        ("retrieval_opt", "檢索優化", "切段、集名、摘要、\nreranker、前後段\n→ 結果：V4", YELLOW_SOFT)]):
    x = 0.8 + i * 2.9
    box(s, x, 1.45, 2.6, 2.3, fill=f)
    text(s, x + 0.1, 1.57, 2.4, 0.35, [(name, {"bold": True, "size": 16, "color": DARK})], align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 1.95, 2.4, 0.3, [(sub, {"size": 12, "color": MUTED})], align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 2.4, 2.4, 1.2, [(body, {"size": 12})], align=PP_ALIGN.CENTER)
    if i < 2:
        arrow(s, x + 2.62, 2.6, x + 2.88, 2.6)
text(s, 0.8, 4.0, 8.4, 1.0, [
    ("每一層的起點是上一層選出的版本，只改一個環節，才知道進步是哪個改動帶來的", {"bullet": True}),
    ("每個改動都和起點做成對比較；用同一組 70 題、同一個 judge", {"bullet": True}),
], size=13, gap=6)
notes(s, """評估分層進行，每一層只改一個環節，起點是上一層選出來的版本，這樣才知道進步是哪個改動帶來的。
baseline 是產品原本的管線；data_opt 改逐字稿，最後沒有變體有可測得的好處，保留 baseline；retrieval_opt 改切段和檢索，最後選出 V4。""")
made["roadmap"] = s

# 9-11 dataset and ASR selection: kept from v2 (built above in build.py's v2 code is gone; rebuild here)
s = new_slide("評估資料集：Acquired podcast")
text(s, 0.8, 1.32, 4.6, 2.4, [
    ([("Kaggle：", {"bold": True}), ("Acquired Podcast Transcripts and RAG Evaluation", {})], {"bullet": True}),
    ("200 集逐字稿，共約 350 萬字（英文）", {"bullet": True}),
    ("QA-evaluation.csv：80 題，來自其中 27 集", {"bullet": True}),
    ("27 集音檔從 RSS 下載：75.5 小時、4.1 GB", {"bullet": True}),
    ("排除 10 題，計分 70 題；看結果之前就凍結", {"bullet": True}),
], size=13, gap=6)
table(s, 0.8, 3.65, 4.4, [["排除原因", "題數"], ["答案不唯一", "4"], ["答案不在逐字稿裡", "3"], ["題意模糊", "3"]],
      col_w=[3.2, 1.2], row_h=0.3, size=11)
stat(s, 5.6, 1.35, 1.1, "27", "集", vsize=30)
stat(s, 6.8, 1.35, 1.1, "80", "題", vsize=30)
stat(s, 8.0, 1.35, 1.2, "70", "題計分", color=GREEN, vsize=30)
text(s, 5.6, 2.65, 3.6, 0.3, [("例：各集的題數與長度", {"bold": True, "size": 12, "color": DARK})])
table(s, 5.6, 3.0, 3.6, [["集數", "題數", "秒數"], ["Qualcomm", "6", "8874 s"], ["SpaceX", "5", "9912 s"],
                         ["Enron", "5", "12786 s"], ["Bitcoin", "4", "11637 s"]], col_w=[1.6, 0.8, 1.2], row_h=0.3, size=11)
notes(s, """評估資料是 Kaggle 上的 Acquired podcast：200 集逐字稿，其中 27 集有 80 題問答。我從 RSS 下載這 27 集的音檔，一共 75.5 小時。
80 題裡排除 10 題：答案不唯一、答案不在逐字稿裡、或題意模糊，最後計分 70 題。排除是看結果之前就凍結的，不能依系統的表現刪題。""")
made["dataset"] = s

s = new_slide("ASR 選型 1：排行榜初選")
text(s, 0.8, 1.3, 8.4, 0.75, [
    ([("來源：", {"bold": True}), ("Hugging Face Open ASR Leaderboard 2026，English Long-Form WER（長文本）", {})], {"bullet": True}),
    ([("篩選條件：", {"bold": True}), ("支援英語、符合硬體限制（RTX 5060 8GB）、WER 低優先、穩定度高", {})], {"bullet": True}),
], size=13, gap=4)
table(s, 0.8, 2.2, 8.4, [
    ["ASR 模型", "WER", "RTFx", "參數量", "模型大小", "穩定性", "多語言"],
    ["TheStageAI/thewhisper-large-v3-turbo", "10.68%", "2601.44", "0.8B", "1.6GB", "中。Whisper 系列，靜音段可能憑空產生文字或重複同一句。", "99 種"],
    ["nvidia/parakeet-tdt-0.6b-v3", "12.60%", "1419.11", "0.6B", "2.4GB", "高。不會憑空編內容，長音檔可以整段處理，社群使用經驗多。", "25 種"],
    ["openai/whisper-large-v3-turbo", "12.82%", "373.78", "0.8B", "1.6GB", "中高。生態最成熟，社群使用經驗多", "99 種"],
], col_w=[2.3, 0.7, 0.75, 0.65, 0.75, 2.6, 0.65], row_h=0.55, size=10, head_size=10, left_cols=(0, 5))
footnote(s, "RTFx = 音檔秒數 ÷ 處理秒數（越大越快）")
notes(s, """ASR 模型先從 Hugging Face 的 Open ASR Leaderboard 初選，看長文本的 WER。條件是支援英語、8GB 顯卡跑得動、WER 低而且穩定。
留下三個候選。排行榜上 TheStageAI 的 WER 最低，但要在我們的音檔上實測才算數。""")
made["asr1"] = s

s = new_slide("ASR 選型 2：實測")
text(s, 0.8, 1.3, 8.4, 1.0, [
    ("用 Qualcomm 前 20 分鐘音檔實測，以 Kaggle 逐字稿當標準答案", {"bullet": True}),
    ("長文本不代表切段要長：模型怎麼消化長音檔，由各家自己的策略決定", {"bullet": True}),
    ("切段策略：效仿 large-v3-turbo，用 VAD 在停頓處切、每段最多 30 秒", {"bullet": True}),
], size=12, gap=3)
table(s, 0.8, 2.35, 5.6, [
    ["ASR 模型", "WER", "RTFx", "專有名詞", "峰值 VRAM"],
    ["TheStageAI/thewhisper-large-v3-turbo", "13.94%", "34.1", "104/111 (93.7%)", "6676 MiB"],
    ["nvidia/parakeet-tdt-0.6b-v3", "14.95%", ("292.7", RED), "103/111 (92.8%)", "7746 MiB"],
    ["openai/whisper-large-v3-turbo", ("11.78%", RED), "92.3", ("105/111 (94.6%)", RED), ("5335 MiB", RED)],
], col_w=[2.25, 0.7, 0.6, 1.2, 0.85], row_h=0.42, size=10, head_size=10, highlight={3})
box(s, 6.6, 2.35, 2.6, 1.75, fill=WHITE)
text(s, 6.7, 2.42, 2.45, 1.7, [
    ([("WER", {"bold": True}), (" =（替換 + 刪除 + 插入）÷ 總字數", {})], {}),
    ([("RTFx", {"bold": True}), (" = 音檔秒數 ÷ 處理秒數", {})], {}),
    ([("專有名詞：", {"bold": True}), ("人名、地名、公司名、產品名。常用它們來提問，轉錄錯了就檢索不到（挑首字母大寫、不在句首的詞）", {})], {}),
], size=10, gap=5)
box(s, 0.8, 4.4, 5.6, 0.45, fill=YELLOW_SOFT, line=None)
text(s, 0.9, 4.45, 5.4, 0.35, [([("選擇：", {"bold": True}), ("openai/whisper-large-v3-turbo（產品用 faster-whisper 版本）", {})], {})],
     size=12, anchor=MSO_ANCHOR.MIDDLE)
notes(s, """再用 Qualcomm 的前 20 分鐘實測，用 Kaggle 的逐字稿當標準答案，切段策略統一用 VAD。
結果原版 whisper-large-v3-turbo 的 WER 最低、專有名詞最準、顯存也最省，所以選它；parakeet 最快，但 WER 和顯存都比較差。產品裡用的是 faster-whisper 版本。""")
made["asr2"] = s

# 11a RAG model choices (the ASR choice is on the two slides above)
s = new_slide("RAG 元件選型")
table(s, 0.8, 1.25, 8.4, [
    ["元件", "選擇", "為什麼選它", "代價"],
    ["LLM", "qwen3:8b\nOllama、Q4_K_M",
     "地端：資料不出本機；量化後 5.23 GB，和 turbo（5.3 GB）輪流用 8 GB 顯卡剛好放得下，14B 量化後約 9 GB 放不下；可關閉 thinking 模式，回答一樣但快很多",
     "8B 偏保守：用詞稍有不同就拒答"],
    ["Embedding", "bge-small-en-v1.5\n384 維",
     "資料是英文 podcast，用英文專用模型；3,340 萬參數、約 130 MB，CPU 就跑得動，不搶 GPU",
     "小模型的語意理解有限，靠 BM25 和 reranker 補"],
    ["向量庫", "Qdrant（server）",
     "原生支援 dense + BM25 sparse 混合檢索、伺服器端 RRF 融合；web 和 worker 兩個程序同時存取",
     "多一個服務，記憶體上限 1G"],
    ["Reranker", "bge-reranker-base\nCPU",
     "cross-encoder 把問題和 chunk 一起讀，比只比向量準；在 CPU 上每題 1.32 秒（門檻 2 秒），不和 qwen 搶 GPU；CR 顯著 +8.6 個百分點",
     "web 記憶體 1.5G → 3G"],
    ["評分 LLM", "gpt-oss-120b\nGroq API",
     "比被評的 8B 強很多，又是不同家族，不會偏袒自己；120B 本機跑不動，用 API；MoE 每次只啟用約 5B 參數，在 Groq 上快又便宜",
     "每個版本約 110 萬 tokens；重跑有雜訊"],
], col_w=[0.95, 1.55, 4.3, 1.6], row_h=0.6, size=10, head_size=11, left_cols=(0, 1, 2, 3), bold_cols=(0,))
s.shapes[-1].table.rows[0].height = Inches(0.36)
footnote(s, "共同條件：8 GB 顯卡（RTX 5060）、產品全部地端；只有評估時的評分 LLM 用外部 API。")
notes(s, """ASR 前面講過了，這頁是 RAG 其他元件的選型。共同的限制是一張 8 GB 顯卡，而且產品要全部在本機跑。
LLM 選 qwen3:8b。量化後 5.23 GB，要和 5.3 GB 的 turbo 輪流用 8 GB 顯卡，8B 是放得下的最大尺寸，14B 量化後約 9 GB 就放不下了。qwen3 可以關掉 thinking 模式，回答內容一樣但快很多。代價是 8B 比較保守，這是後面拒答分析看到的問題。
Embedding 用 bge-small 英文版，因為資料是英文 podcast；它只有 3 千多萬參數，CPU 就能跑，把 GPU 留給 ASR 和 LLM。
向量庫選 Qdrant，因為它原生支援 dense 加 BM25 的混合檢索，而且在伺服器端做 RRF 融合；web 和 worker 要同時存取，所以用 server 模式。
Reranker 是 cross-encoder，把問題和 chunk 一起讀，比單純比向量準。放在 CPU 上，每題 1.32 秒，在 2 秒的門檻內，也不搶 GPU；評估顯示它讓 Context Recall 顯著提升 8.6 個百分點。
評分的 judge 要比被評的模型強很多，而且不能是同一家族，避免偏袒自己。120B 在本機跑不動，所以用 Groq 的 API；gpt-oss-120b 是 MoE，每次只啟用約 50 億參數，所以又快又便宜，一個版本大約 110 萬 tokens。""")
made["models"] = s

# 11b architecture decisions
s = new_slide("架構設計的考量")
for i, (h, body) in enumerate([
    ("Celery + Redis：轉錄放背景", [
        ("96 分鐘的音檔要約 5 分鐘，HTTP 不能等；FastAPI 收到檔案就回「processing」", {"bullet": True}),
        ("Redis 當佇列和結果後端，輕量（512 MB）", {"bullet": True}),
    ]),
    ("一次只轉錄一個檔", [
        ("worker concurrency = 1：兩個上傳不會同時在 8 GB 顯卡上跑 turbo", {"bullet": True}),
        ("轉錄狀態存 SQLite，前端輪詢 /status", {"bullet": True}),
    ]),
    ("GPU 只留給最重的兩個模型", [
        ("GPU：turbo（ASR）、qwen3:8b（LLM）", {"bullet": True}),
        ("CPU：embedding、BM25、reranker", {"bullet": True}),
    ]),
    ("LLM 成本放在上傳時", [
        ("每集摘要在上傳時做一次（FTX 那集 9 次呼叫），提問時不多呼叫 LLM", {"bullet": True}),
        ("提問延遲只多 reranker 的約 1.3 秒", {"bullet": True}),
    ]),
    ("web 和 worker 分開容器", [
        ("worker 掛 GPU、上限 6G；web 只用 CPU、上限 3G", {"bullet": True}),
        ("模型第一次用到才載入，啟動快；第一題較慢（23 秒）", {"bullet": True}),
    ]),
    ("回答可驗證", [
        ("只根據 context 回答，找不到就回固定的拒答句", {"bullet": True}),
        ("回傳檔名和 chunk 編號；重複上傳用 Qdrant 的 source_audio 擋下", {"bullet": True}),
    ]),
]):
    col, row = i % 3, i // 3
    x, y = 0.8 + col * 2.85, 1.35 + row * 1.8
    box(s, x, y, 2.7, 1.6, fill=ROW_ALT if row == 0 else WHITE)
    text(s, x + 0.1, y + 0.08, 2.5, 0.35, [(h, {"bold": True, "size": 12, "color": DARK})])
    text(s, x + 0.1, y + 0.45, 2.5, 1.1, body, size=11, gap=3)
notes(s, """這頁是架構設計的考量。
第一，轉錄很慢，96 分鐘的音檔上傳到能提問要 5 分鐘，HTTP 請求不能一直等，所以用 Celery 加 Redis 把轉錄丟到背景，FastAPI 收到檔案就回 processing，前端再輪詢狀態。
第二，worker 的 concurrency 設 1，一次只轉錄一個檔，避免兩個上傳同時在 8 GB 顯卡上跑 turbo。
第三，GPU 只留給最重的兩個模型：turbo 和 qwen；embedding、BM25、reranker 都放 CPU。
第四，LLM 的成本放在上傳時：每集摘要在上傳時做一次，提問時不多呼叫 LLM，所以提問只多 reranker 的 1.3 秒。
第五，web 和 worker 分成兩個容器：worker 掛 GPU，web 只用 CPU，各自設記憶體上限；模型都是第一次用到才載入。
第六，回答要可驗證：只能根據 context 回答，找不到就回固定的拒答句，並回傳出處；重複上傳會被擋下。""")
made["arch_design"] = s

# 12 ASR metrics
s = new_slide("評估指標 1：ASR")
text(s, 0.8, 1.25, 8.4, 0.35, [("拿 ASR 逐字稿和 27 集的參考逐字稿比對，報 27 集合計", {"size": 12, "color": MUTED})])
table(s, 0.8, 1.65, 8.4, [
    ["指標", "怎麼算", "量的是什麼"],
    ["WER", "字詞錯誤率。先正規化：小寫、去標點、去口頭語；扣掉凍結的廣告、片頭片尾區段", "整體轉錄準確度"],
    ["專有名詞召回", "參考稿裡首字母大寫、不在句首的詞，ASR 稿有沒有拼對。11,276 個詞、40,604 次出現", "名字拼得對不對；data_opt 的主要目標"],
    ["答案關鍵詞召回", "80 題標準答案的 156 個關鍵詞，ASR 稿裡有沒有出現", "ASR 有沒有弄壞答案所在的文字；只當護欄"],
], col_w=[1.5, 4.6, 2.3], row_h=0.62, size=11, left_cols=(0, 1, 2))
text(s, 0.8, 4.3, 8.4, 0.7, [
    ([("不偷看答案：", {"bold": True}), ("方法用的詞表只取自 metadata 和 27 集以外的 173 集；指標只當量尺，不當方法的輸入。答案關鍵詞只綁定這 80 題，拿來挑方法會 overfit。", {})], {}),
], size=12)
notes(s, """ASR 的指標有三個。WER 是整體錯字率；專有名詞召回看人名、公司名有沒有拼對，因為使用者常用這些詞提問；答案關鍵詞召回看 ASR 有沒有弄壞答案所在的文字。
有一個原則：方法用的詞表只來自評估以外的 173 集，指標只當量尺。答案關鍵詞只綁定這 80 題，只能當護欄，拿來挑方法會 overfit 到這 70 題。""")
made["metrics_asr"] = s

# 13 RAGAS
s = new_slide("評估指標 2：RAGAS")
text(s, 0.8, 1.25, 8.4, 0.6, [
    ("LLM-as-a-judge：RAGAS 為每個指標寫好固定的 prompt，請 judge LLM 逐條判斷，再用固定公式算成 0%～100%。judge 只判斷，不自己給分。",
     {"size": 12}),
])
table(s, 0.8, 1.9, 8.4, [
    ["指標", "階段", "judge 判斷什麼", "怎麼算成分數"],
    ["Context Recall", "檢索", "標準答案的每條陳述，能不能在 5 個 chunk 裡找到", "找得到的陳述 ÷ 全部陳述"],
    ["Context Precision", "檢索", "每個 chunk 對得到標準答案有沒有用", "有用的 chunk 排得越前面越高"],
    ["Faithfulness", "生成", "qwen 回答的每條陳述，能不能從 chunk 推得", "推得到的陳述 ÷ 全部陳述"],
    ["Answer Correctness", "生成", "回答和標準答案的陳述：TP、FP、FN", "0.75 × 事實 F1 + 0.25 × 語意相似度"],
], col_w=[1.7, 0.7, 3.4, 2.6], row_h=0.4, size=11, left_cols=(0, 2, 3))
box(s, 0.8, 4.15, 4.1, 0.95, fill=ROW_ALT, line=None)
text(s, 0.92, 4.19, 3.9, 0.9, [
    ("judge 設定", {"bold": True, "size": 11, "color": DARK}),
    ("Groq 上的 gpt-oss-120b，和被評的 qwen 是不同模型", {"bullet": True}),
    ("temperature 0、top_p 0.1、reasoning_effort low、max_tokens 4096", {"bullet": True}),
], size=10, gap=2)
box(s, 5.1, 4.15, 4.1, 0.95, fill=ROW_ALT, line=None)
text(s, 5.22, 4.19, 3.9, 0.9, [
    ("派發與評分時間", {"bold": True, "size": 11, "color": DARK}),
    ("付費 key、16 個 worker 並行，限速在每分鐘 25 萬 tokens 內；429 依 retry-after 自動重試", {"bullet": True}),
    ("每個版本 770 次呼叫、約 110 萬 tokens，4–5 分鐘", {"bullet": True}),
], size=10, gap=2)
notes(s, """RAG 的品質用 RAGAS 評估。它的做法是 LLM-as-a-judge：每個指標有固定的 prompt，請 judge 逐條判斷，例如這條陳述能不能從 chunk 找到，再用 RAGAS 的公式算成分數，分數不是 judge 自己給的。
Context Recall 和 Precision 評檢索，Faithfulness 和 Answer Correctness 評生成。前兩個只看題目、chunk 和標準答案，不看 qwen 的回答，所以拒答不影響它們。
下面是評分的設定。judge 是 Groq 上的 gpt-oss-120b，和被評的 qwen 是不同的模型；temperature 設 0，讓判斷盡量固定；max_tokens 調到 4096，因為 gpt-oss 會先花 token 推理，RAGAS 預設的 1024 會被截斷。
派發方面，用付費 key 開 16 個 worker 同時評，每個 worker 一次評一題，整體限速在 key 每分鐘 25 萬 tokens 的額度內；遇到 429 由 client 依 retry-after 自動重試。一個版本 70 題、每題 11 次呼叫，約 110 萬 tokens，實測 258 到 262 秒評完。一開始用免費 key 一次只送一個請求，一個版本要分兩天，所以才改成付費 key 並行。""")
made["ragas"] = s

# 14 how CP / CR are computed
s = new_slide("RAGAS 怎麼算：Context Precision")
text(s, 0.8, 1.25, 4.3, 0.35, [("每個 chunk 各問 judge 一次：對得到答案有沒有用？", {"bold": True, "size": 12, "color": DARK})])
for k, (v, f) in enumerate([("1", YELLOW), ("0", WHITE), ("1", YELLOW), ("0", WHITE), ("0", WHITE)]):
    x = 0.8 + k * 0.85
    b = box(s, x, 1.7, 0.75, 0.55, fill=f)
    tf = b.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    _run(p, f"#{k + 1}：{v}", 12, f == YELLOW, TEXT)
text(s, 0.8, 2.4, 4.3, 1.6, [
    ("第 1 名有用：前 1 名有 1 個有用 → 1/1 = 100%", {"bullet": True}),
    ("第 3 名有用：前 3 名有 2 個有用 → 2/3 = 66.7%", {"bullet": True}),
    ([("CP = (100% + 66.7%) ÷ 2 = ", {}), ("83.3%", {"bold": True})], {"bullet": True}),
    ("同樣 2 個有用的，排在第 4、5 名只有 32.5%", {"bullet": True, "color": MUTED}),
], size=12, gap=4)
box(s, 5.4, 1.25, 3.8, 3.65, fill=WHITE)
text(s, 5.55, 1.33, 3.55, 3.5, [
    ("送給 judge 的 prompt（每次呼叫）", {"bold": True, "size": 12, "color": DARK}),
    ("1. 指標說明：「verify if the context was useful in arriving at the given answer」", {"size": 10}),
    ("2. 輸出的 JSON schema：{reason, verdict}", {"size": 10}),
    ("3. 3 個 few-shot 範例", {"size": 10}),
    ("4. 本題輸入：{question, context, answer（標準答案）}", {"size": 10}),
    ("Context Recall 類似：5 個 chunk 接成一段只問一次，judge 把標準答案拆成陳述，逐條標 0／1，CR = 標 1 的比例。", {"size": 10, "color": MUTED}),
    ("前三段固定不變 → 命中 Groq 的 prefix cache，輸入 token 約 6 成免重算。", {"size": 10, "color": MUTED}),
], gap=5)
notes(s, """以 Context Precision 為例說明 RAGAS 怎麼算。檢索到的 5 個 chunk，每個各問 judge 一次：這個 chunk 對得到標準答案有沒有用，回答 0 或 1。
假設判定依序是 1、0、1、0、0。第 1 名有用時，前 1 名的命中率是 100%；第 3 名有用時，前 3 名有 2 個有用，是 66.7%；平均起來 CP 是 83.3%。同樣兩個有用的 chunk 如果排在第 4、5 名，只有 32.5%，所以 CP 衡量的是有用的 chunk 排得多前面。
右邊是每次呼叫的 prompt 結構：指標說明、輸出格式、範例、本題輸入。前三段固定，所以能命中 Groq 的 prefix cache。""")
made["ragas_calc"] = s

# 15 statistics
s = new_slide("怎麼判斷是真的進步：成對 bootstrap")
text(s, 0.8, 1.35, 4.2, 3.0, [
    ("每一題算「新版 − 舊版」的差，同一題兩版比，題目難易互相抵銷", {"bullet": True}),
    ("從 70 個差值有放回地抽 70 個、算平均，重複 1 萬次", {"bullet": True}),
    ("取中間 95% 當信賴區間：整段 > 0 才算顯著進步，整段 < 0 才算顯著變差", {"bullet": True}),
    ("和 baseline 比時改成「以集數」重抽：同一集的題目會一起變動，區間比較誠實", {"bullet": True}),
], size=12, gap=8)
box(s, 5.25, 1.4, 3.95, 3.3)
text(s, 5.4, 1.5, 3.7, 0.35, [("例：V2 vs V1 的 Context Recall", {"bold": True, "size": 13, "color": DARK})])
ax_y, x0, x1, lo_v, hi_v = 3.2, 5.55, 8.9, -5.0, 20.0
X = lambda v: x0 + (v - lo_v) / (hi_v - lo_v) * (x1 - x0)
ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x0), Inches(ax_y), Inches(x1), Inches(ax_y))
ln.line.color.rgb = MUTED
box(s, X(0.7), ax_y - 0.12, X(16.4) - X(0.7), 0.24, fill=YELLOW, line=None, shape=MSO_SHAPE.RECTANGLE)
z = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(X(0)), Inches(ax_y - 0.35), Inches(X(0)), Inches(ax_y + 0.35))
z.line.color.rgb = DARK
z.line.width = Pt(1.5)
box(s, X(8.6) - 0.08, ax_y - 0.08, 0.16, 0.16, fill=DARK, line=None, shape=MSO_SHAPE.OVAL)
text(s, X(8.6) - 0.8, ax_y - 0.62, 1.6, 0.3, [("平均 +8.6 個百分點", {"size": 11, "bold": True})], align=PP_ALIGN.CENTER)
text(s, X(0) - 0.3, ax_y + 0.38, 0.6, 0.3, [("0", {"size": 11, "bold": True})], align=PP_ALIGN.CENTER)
text(s, X(0.7) - 0.2, ax_y + 0.16, 0.8, 0.3, [("+0.7", {"size": 10, "color": MUTED})], align=PP_ALIGN.CENTER)
text(s, X(16.4) - 0.5, ax_y + 0.16, 1.0, 0.3, [("+16.4", {"size": 10, "color": MUTED})], align=PP_ALIGN.CENTER)
text(s, 5.4, 3.95, 3.7, 0.7, [("整段在 0 的右邊 → 顯著進步。\n70 題只抓得到約 ±9 個百分點以上的差距。", {"size": 11})])
notes(s, """平均高一點不代表真的進步，所以每個比較都用成對 bootstrap。每一題算新版減舊版，從這 70 個差值重抽 1 萬次，取中間 95% 當信賴區間；整段大於 0 才算顯著進步。
右邊是實際例子：V2 對 V1 的 Context Recall 平均多 8.6 個百分點，區間從 +0.7 到 +16.4，整段在 0 的右邊，所以顯著。
70 題的限制是只抓得到大約正負 9 個百分點以上的差距。和 baseline 比的時候，我改成以集數為單位重抽，因為同一集的題目常常一起變動。""")
made["stats"] = s

# 16 baseline
s = new_slide("Baseline：產品原本的管線")
text(s, 0.8, 1.3, 8.4, 0.4, [("ASR 稿直接建索引：1000 字元切段、混合檢索前 5 名、qwen3:8b 回答", {"size": 12, "color": MUTED})])
text(s, 0.8, 1.75, 4.0, 0.35, [("ASR（27 集合計）", {"bold": True, "size": 14, "color": DARK})])
stat(s, 0.8, 2.15, 1.3, "15.43%", "WER", vsize=24)
stat(s, 2.15, 2.15, 1.3, "93.1%", "專有名詞（次數）", vsize=24)
stat(s, 3.5, 2.15, 1.3, "130/131", "答案關鍵詞", vsize=24)
text(s, 5.2, 1.75, 4.0, 0.35, [("RAG（70 題）", {"bold": True, "size": 14, "color": DARK})])
for i, (v, l) in enumerate([("81.7%", "Context Recall"), ("64.6%", "Context Precision"), ("81.2%", "Faithfulness"),
                            ("59.0%", "Answer Correctness")]):
    stat(s, 5.2 + (i % 2) * 2.0, 2.15 + (i // 2) * 1.05, 1.9, v, l, vsize=24)
box(s, 0.8, 3.45, 4.0, 1.5, fill=YELLOW_SOFT, line=None)
text(s, 0.95, 3.55, 3.7, 1.35, [
    ([("7 題拒答", {"bold": True}), ("：qwen 回「The answer cannot be found in the documents.」", {})], {}),
    ("5 題是檢索沒找到答案；2 題答案在 chunk 裡，qwen 太保守", {"size": 11, "color": MUTED}),
], size=12)
notes(s, """這是 baseline，產品原本的管線。ASR 的 WER 是 15.43%，專有名詞的出現次數有 93% 拼對；參考稿找得到 131 個答案關鍵詞，ASR 稿找得到 130 個，ASR 幾乎沒有弄丟答案。
RAG 方面 Context Recall 81.7%、Precision 64.6%、Answer Correctness 59.0%。70 題有 7 題拒答，其中 5 題是檢索沒找到答案。""")
made["baseline"] = s

# 17 data_opt experiments
s = new_slide("data_opt：四個逐字稿實驗")
for i, (n, name, how, issue) in enumerate([
        ("1", "prompt", "轉錄時用 initial_prompt 提示集名和詞表前 60 個名字", "整集重新轉錄，標點斷句處處不同；產品要有集名"),
        ("2", "llm", "qwen3:8b 參考詞表逐段校正拼字，字數變動 > 5% 就退回原文", "改對和改錯互相抵銷，例如 LVMH→LVM"),
        ("3", "prompt_llm", "1 + 2 組合：在 prompt 的逐字稿上再做 LLM 校正", "繼承兩者的問題"),
        ("4", "adcut", "贊助口播用規則切（99 段），其餘宣傳交給 qwen 逐句判斷", "qwen 誤刪約 30–40 句正文")]):
    x, y = 0.8 + (i % 2) * 4.3, 1.35 + (i // 2) * 1.85
    box(s, x, y, 4.1, 1.7)
    badge(s, x + 0.15, y + 0.15, n)
    text(s, x + 0.6, y + 0.12, 3.4, 0.42, [(name, {"bold": True, "size": 15, "color": DARK})], anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.15, y + 0.62, 3.8, 1.05, [(how, {"size": 12}), ([("已知問題：", {"bold": True}), (issue, {})], {"size": 11, "color": MUTED})])
footnote(s, "防止偷看答案：詞表只取自 metadata 和 27 集以外的 173 集逐字稿")
notes(s, """data_opt 做了四個實驗。prompt：轉錄時把集名和常見人名提示給 Whisper。llm：轉錄後讓 qwen 參考詞表校正拼字，字數變太多就退回原文。
prompt_llm 是前兩個的組合。adcut 是刪廣告：贊助口播用規則切，其他宣傳交給 qwen 判斷。詞表只來自評估以外的 173 集，避免偷看答案。""")
made["data_exps"] = s

# 18 rule 1
s = new_slide("規則 1：ASR 指標")
table(s, 0.8, 1.35, 8.4, [
    ["變體", "WER", "專有名詞（不重複）", "專有名詞（次數）", "占全部次數", "答案關鍵詞", "規則 1"],
    ["prompt", "15.42%", "+25", "+130", "+0.32%", "±0", ("通過", GREEN)],
    ["llm", "15.43%", "+24", "+102", "+0.25%", "+1", ("通過", GREEN)],
    ["prompt_llm", "15.44%", "+38", "+189", "+0.47%", "±0", ("通過", GREEN)],
    ["adcut", "15.60%", "−150", "−478", "−1.18%", "±0", ("未通過", RED)],
], col_w=[1.4, 1.0, 1.4, 1.3, 1.1, 1.1, 1.1], row_h=0.36, size=12)
text(s, 0.8, 3.35, 8.4, 1.6, [
    ("規則：WER 降 ≥ 0.3 個百分點，或專有名詞多對 ≥ 2 個；而且不能變差", {"bullet": True, "color": MUTED}),
    ("ASR 的改善都很小：最多的 prompt_llm 也只改對 0.47% 的專有名詞，答案關鍵詞幾乎沒變", {"bullet": True}),
    ("adcut 沒過是預期中的：參考稿裡也有同樣的口播，刪掉就被算成少對；它的目的是看檢索", {"bullet": True}),
], size=13, gap=6)
notes(s, """規則 1 看 ASR 指標。前三個都通過，但改善很小：最多的 prompt_llm 也只多拼對 189 次，占全部專有名詞出現次數的 0.47%，答案關鍵詞幾乎沒變。
adcut 沒通過是預期中的，因為參考稿本身也含有同樣的廣告口播。它的目的是看檢索會不會變好，所以照樣進規則 2。""")
made["rule1"] = s

# 19 rule 2
s = new_slide("規則 2：RAG 護欄")
text(s, 0.8, 1.22, 8.4, 0.3, [("和 baseline 的差（個百分點），下面是 95% 信賴區間", {"size": 11, "color": MUTED})])
table(s, 0.8, 1.55, 8.4, [
    ["變體", "Context Recall", "Context Precision", "Answer Correctness", "拒答", "護欄"],
    ["prompt", "−1.1\n[−8.9, +6.8]", "−1.8\n[−9.1, +5.5]", "+2.1\n[−5.1, +9.2]", "6", ("通過", GREEN)],
    ["llm", "−0.7\n[−2.1, +0.0]", "−0.5\n[−6.4, +5.4]", "−2.7\n[−7.2, +1.1]", "7", ("通過", GREEN)],
    ["prompt_llm", "−5.0\n[−14.3, +3.6]", "−5.4\n[−13.4, +2.8]", "−1.6\n[−10.3, +7.0]", "4", ("通過", GREEN)],
    ["adcut", "−3.3\n[−10.7, +3.8]", "+0.9\n[−6.8, +8.5]", "−2.6\n[−8.5, +3.1]", "9", ("通過", GREEN)],
], col_w=[1.4, 1.75, 1.75, 1.75, 0.75, 1.0], row_h=0.5, size=12)
text(s, 0.8, 4.15, 8.4, 0.9, [
    ("規則：CR 和 AC 都不能顯著變差。四個都通過，但沒有一個在檢索上顯著變好，CR 的平均反而都略降", {"bullet": True}),
    ("baseline 拒答 7 題：prompt_llm 最少（4），adcut 最多（9）", {"bullet": True}),
], size=13, gap=6)
notes(s, """規則 2 是 RAG 護欄：Context Recall 和 Answer Correctness 都不能比 baseline 顯著變差。
四個變體的信賴區間都跨過 0，所以都通過護欄；但也沒有一個在檢索上顯著變好，CR 的平均反而都略降。為什麼會這樣，下兩頁說明。""")
made["rule2"] = s

# 20 refusal (data_opt)
s = new_slide("為什麼 qwen 拒答")
card(s, 0.8, 1.35, 4.1, 2.0, "檢索沒找到答案（多數）", [
    ("q28、q80 在每個 data_opt 變體都沒檢索到答案，CR = 0%", {"bullet": True}),
    ("逐字稿一點小改動，答案 chunk 就可能擠進或掉出前 5 名：prompt 救回 q06、q40，卻弄丟 q43", {"bullet": True}),
], num="1", size=12)
card(s, 5.1, 1.35, 4.1, 2.0, "答案在 chunk 裡，qwen 太保守", [
    ("q49：chunk 寫「40% of the voting power」，題目問「持股」→ 拒答", {"bullet": True}),
    ("q43：chunk 有「the crazy 5% rent charge」，沒連到「租金占營收比」", {"bullet": True}),
], num="2", size=12)
box(s, 0.8, 3.6, 8.4, 0.95, fill=YELLOW_SOFT, line=None)
text(s, 0.95, 3.68, 8.1, 0.9, [
    ([("不跳過拒答題：", {"bold": True}), ("拒答是系統的結果，不是題目的問題；用 baseline 的表現刪題，會刪掉變體能改進的地方。", {})], {}),
    ([("評分修正：", {"bold": True}), ("RAGAS 在回答拆不出陳述時把事實分數當滿分；改成 0（事前寫進 spec 的事後修訂）。", {})], {}),
], size=12)
notes(s, """拒答分兩類。多數是檢索沒找到答案，qwen 照規定拒答；而且逐字稿一點小改動，答案 chunk 就可能擠進或掉出前 5 名。
第二類是答案其實在 chunk 裡，但 qwen 太保守，例如 q49 把持股和投票權當成不同的東西。
另外兩個決定：拒答題不能跳過；RAGAS 會把拆不出陳述的拒答當成滿分，已經修正為 0。""")
made["refusal"] = s

# 21 chunk reshuffling
s = new_slide("關鍵發現：分數變化多半是切點洗牌")
text(s, 0.8, 1.3, 8.4, 0.4, [("q08：「How much money did the Arnaut family offer to buy out the Boussac group?」答案：$15 million",
                              {"size": 12, "color": MUTED})])
for r, (label, cells) in enumerate([("baseline", [("#35", None), ("#36  Boussac + $15M", YELLOW), ("#37", None)]),
                                    ("prompt_llm", [("#35", None), ("#36  Boussac", LINE), ("#37  $15M", LINE)])]):
    y = 1.85 + r * 0.7
    text(s, 0.8, y, 1.3, 0.45, [(label, {"bold": True, "size": 12, "color": DARK})], anchor=MSO_ANCHOR.MIDDLE)
    for c, (t, f) in enumerate(cells):
        b = box(s, 2.1 + c * 1.75, y, 1.65, 0.45, fill=f or WHITE)
        tf = b.text_frame
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        _run(p, t, 11, f == YELLOW, TEXT)
text(s, 7.45, 1.85, 1.8, 1.2, [("前面 125 處小改動（多數只是標點）→ 答案句後移約 170 字元 → 被切成兩半，CR 100% → 0%", {"size": 11})])
text(s, 0.8, 3.45, 8.4, 0.35, [("不用答案關鍵詞、逐題比對支持答案的 chunk 文字：", {"bold": True, "size": 13, "color": DARK})])
stat(s, 0.8, 3.85, 2.0, "34", "題 CR 有變化", vsize=26)
stat(s, 2.9, 3.85, 2.0, "4", "題是真效果", color=RED, vsize=26)
stat(s, 5.0, 3.85, 2.0, "≈ 0.5%", "ASR 改到的專有名詞", vsize=26)
text(s, 7.1, 3.9, 2.1, 1.1, [("1000 字元切段對任何改動都很敏感，雜訊蓋過 ASR 的效果", {"size": 11, "bold": True})])
notes(s, """這是 data_opt 最重要的發現。q08 的答案句在每份逐字稿裡一字不差，但 prompt_llm 前面有 125 處小改動，多數只是標點，讓答案句往後移了 170 個字元。
chunk 每 1000 字元切一刀，切點跟著移動，答案被切成兩半，兩半都沒排進前 5 名。
逐題比對 34 題 CR 有變化的題目，只有 4 題是 ASR 處理真的改到了內容，其他全是切點洗牌。雜訊遠大於 ASR 的效果，這也是 retrieval_opt 要先處理切段的原因。""")
made["reshuffle"] = s

# 22 three episode groups
s = new_slide("效果穩不穩：依集數分 3 組")
text(s, 0.8, 1.3, 4.3, 2.4, [
    ("70 題的平均可能被少數幾集帶著走", {"bullet": True}),
    ("27 集隨機分成 3 組，每組 9 集；同一集的題目只在同一組", {"bullet": True}),
    ("依題數平衡成 24 / 23 / 23 題，看任何第 4 步結果之前就凍結", {"bullet": True}),
    ("每個版本在 3 組各算一次和 baseline 的差：三組同方向，才算穩定", {"bullet": True}),
], size=12, gap=6)
for g, (n, q) in enumerate([("第 1 組", "9 集・24 題"), ("第 2 組", "9 集・23 題"), ("第 3 組", "9 集・23 題")]):
    x = 5.4 + g * 1.3
    box(s, x, 1.4, 1.15, 1.2, fill=WHITE)
    text(s, x + 0.05, 1.55, 1.05, 0.35, [(n, {"bold": True, "size": 12, "color": DARK})], align=PP_ALIGN.CENTER)
    text(s, x + 0.05, 1.95, 1.05, 0.5, [(q, {"size": 10})], align=PP_ALIGN.CENTER)
box(s, 0.8, 3.75, 8.4, 1.05, fill=YELLOW_SOFT, line=None)
text(s, 0.95, 3.83, 8.1, 0.95, [
    ([("怎麼讀：", {"bold": True}), ("顯著與否仍看 70 題的信賴區間；三組只說明效果在不同集數上穩不穩。", {})], {}),
    ([("組和組本來就差很多：", {"bold": True}), ("baseline 自己的 CR 在三組是 71.5%、91.3%、82.6%。", {})], {}),
], size=12, gap=4)
notes(s, """因為 70 題的平均可能被少數幾集帶著走，我把 27 集隨機分成 3 組，每組 9 集，同一集的題目只在同一組，題數平衡成 24、23、23。分組在看任何第 4 步結果之前就凍結。
每個版本在三組各算一次和 baseline 的差，三組都同方向才算穩定。顯著與否還是看 70 題的信賴區間，三組只說明穩不穩。要注意 baseline 自己的 CR 在三組之間就從 71.5% 跳到 91.3%。""")
made["groups"] = s

# 23 data_opt on 3 groups + decision
s = new_slide("data_opt 的結論：保留 baseline")
text(s, 0.8, 1.25, 5.0, 0.3, [("和 baseline 的差（個百分點，3 組平均）", {"bold": True, "size": 12, "color": DARK})])
hbars(s, 0.8, 1.6, 5.1, ["prompt", "llm", "prompt_llm", "adcut"],
      [("Context Recall", DARK, [-1.2, -0.7, -5.0, -3.5]),
       ("Context Precision", MUTED, [-1.8, -0.6, -5.4, 0.8]),
       ("Answer Correctness", YELLOW, [2.1, -2.7, -1.6, -2.6])], lo=-8, hi=4, step=2, fmt="{:+.1f}", tick_fmt="{:+.0f}")
text(s, 6.05, 1.35, 3.2, 3.7, [
    ("多數差值在三組之間正負不一 → 和雜訊一致", {"bullet": True}),
    ([("只有 prompt_llm", {"bold": True}), (" 的 CR、CP 三組都是負的", {})], {"bullet": True}),
    ("ASR 改善都在專有名詞的 0.5% 以內，碰不到答案", {"bullet": True}),
    ([("決定：data_opt = baseline", {"bold": True, "color": DARK}), ("。沒有變體有可測得的好處；baseline 也最簡單：不需要集名，也不必多跑 qwen", {})], {"bullet": True}),
], size=12, gap=8)
notes(s, """把 data_opt 的四個變體放到 3 組上，左邊是三組平均的差。多數差值在三組之間正負不一，符合雜訊；只有 prompt_llm 在三組都略差。
所以 data_opt 選 baseline：ASR 的改善太小、碰不到答案，沒有變體有可測得的好處，而 baseline 最簡單，產品不需要集名，也不用多跑一次 qwen。""")
made["data_decision"] = s

# 24 retrieval problem analysis
s = new_slide("retrieval_opt：先找出檢索的問題")
stat(s, 0.8, 1.4, 2.0, "22 / 350", "前 5 名的 chunk 剛好結束在句尾", vsize=26)
stat(s, 3.0, 1.4, 2.0, "32 / 70", "題的 5 個 chunk 全來自正確那一集", vsize=26)
stat(s, 5.2, 1.4, 2.0, "8 / 15", "CR 未滿分的題：集對了、段錯了", vsize=26)
stat(s, 7.4, 1.4, 1.8, "~5", "題真的被別集擠掉", vsize=26)
card(s, 0.8, 2.75, 4.1, 1.95, "問題 1：切段很粗糙", [
    ("ASR 稿每集一整行、沒有換行，chunk 幾乎都在句子中間被切斷", {"bullet": True}),
    ("chunk 之間只重疊 20 字元；切點對小改動很敏感", {"bullet": True}),
], num="1", size=12)
card(s, 5.1, 2.75, 4.1, 1.95, "問題 2：找對集，但找錯段", [
    ("多數題的前 5 名都來自正確那一集，偏偏不是含答案的那一段", {"bullet": True}),
    ("只有 32 / 70 題寫了公司名，chunk 內文也常不提公司名", {"bullet": True}),
], num="2", size=12)
notes(s, """進入 retrieval_opt 前，我先從 baseline 的資料找問題。
第一個問題是切段很粗糙：前 5 名的 350 個 chunk 只有 22 個剛好結束在句尾，這也是切點洗牌的根源。
第二個問題是找對集、但找錯段：CR 沒拿滿分的 15 題裡，有 8 題的前 5 名大多來自正確的那一集，只是沒有含答案的那一段。真正被別集擠掉的只有大約 5 題。""")
made["r_problem"] = s

# 25 strategies
s = new_slide("策略：對症，而且產品負擔得起")
table(s, 0.8, 1.32, 8.4, [
    ["#", "策略", "對應的問題", "產品成本"],
    ["①", "句子邊界切段（400 字元）", "問題 1：切在句子中間", "零"],
    ["②", "每個 chunk 開頭注入集名（取自檔名）", "chunk 不提公司名", "零"],
    ["③", "每集一段摘要，加在 chunk 開頭（輕量 Contextual Retrieval）", "補整集脈絡", "每集十幾次 qwen 呼叫"],
    ["④", "Cross-Encoder Reranker（CPU）：取 20 名重排留 5 名", "問題 2：找錯段", "每次提問 +1.32 秒（實測）"],
    ["⑤", "前後段視窗：命中的 chunk 連前後各 1 段一起帶出", "答案跨在兩段之間", "零"],
], col_w=[0.45, 3.85, 2.3, 1.8], row_h=0.42, size=11, left_cols=(1, 2))
text(s, 0.8, 3.95, 8.4, 1.1, [
    ([("刷掉的點子：", {"bold": True}), ("完整版 Contextual Retrieval（每個 chunk 叫一次 qwen，每集多約 9 分鐘）、"
                                     "HyDE／query 改寫（提問時間約兩倍）、Metadata Pre-filtering（38 題得先猜是哪一集，猜錯就救不回）、"
                                     "MMR 去重（可能刪掉同集的相關段落）", {})], {}),
], size=11)
notes(s, """策略的篩選條件有兩個：要對症，而且產品負擔得起。
① 句子邊界切段對應問題 1；② 注入集名、③ 每集摘要，讓 chunk 帶有是哪一集的資訊；④ reranker 對應找錯段，實測在 CPU 上每題多 1.32 秒；⑤ 前後段視窗處理答案跨兩段的情況。
下面是刷掉的點子，主要原因都是成本或風險。""")
made["r_strategy"] = s

# 26 variants
s = new_slide("四個變體")
for i, (n, comp_, why) in enumerate([("V1", "① + ② + ⑤", "零成本，一定做"), ("V2", "V1 + ④ reranker", "看 reranker 的貢獻"),
                                     ("V3", "V1 + ③ 摘要", "看摘要的貢獻"), ("V4", "① ～ ⑤ 全部", "兩者合起來")]):
    x = 0.8 + i * 2.15
    box(s, x, 1.4, 1.95, 1.55, fill=YELLOW_SOFT if n == "V4" else WHITE)
    badge(s, x + 0.75, 1.5, n, d=0.45, size=13)
    text(s, x + 0.1, 2.02, 1.75, 0.4, [(comp_, {"bold": True, "size": 13, "color": DARK})], align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 2.45, 1.75, 0.4, [(why, {"size": 11, "color": MUTED})], align=PP_ALIGN.CENTER)
box(s, 0.8, 3.2, 8.4, 1.5, fill=WHITE)
text(s, 0.95, 3.28, 8.1, 1.4, [
    ("兩種比較，回答兩個問題", {"bold": True, "size": 14, "color": DARK}),
    ([("兩兩比較", {"bold": True}), ("（V2 vs V1、V3 vs V1…）：每個功能在現有基礎上貢獻多少", {})], {"bullet": True}),
    ([("和 baseline 比", {"bold": True}), ("：最後的版本比原本好多少 → 用來選產品版本", {})], {"bullet": True}),
    ("四個變體用同一份 baseline 逐字稿重建索引；回答固定 temperature 0、seed 42", {"bullet": True, "color": MUTED}),
], size=12, gap=4)
notes(s, """變體這樣排：①②⑤ 幾乎零成本，一定做，組成 V1。V2 加 reranker、V3 加摘要，用來看各自的貢獻；V4 是全部。
比較分兩種：兩兩比較回答「每個功能在現有基礎上貢獻多少」；和 baseline 比回答「最後的版本比原本好多少」，用來選產品版本。""")
made["r_variants"] = s

# 27 scores
s = new_slide("retrieval_opt：各版本的分數")
table(s, 0.8, 1.3, 8.4, [
    ["版本", "Context Recall", "Context Precision", "Faithfulness", "Answer Correctness", "拒答"],
    ["baseline", "81.7%", "64.6%", "81.2%", "59.0%", "7"],
    ["V1  ①②⑤", "79.8%", "69.1%", "80.5%", "58.2%", "7"],
    ["V2  + reranker", ("88.3%", GREEN), "72.1%", "81.7%", "61.0%", "5"],
    ["V3  + 摘要", "76.7%", "70.5%", "75.1%", "56.7%", "11"],
    ["V4  全部", "86.0%", ("79.0%", GREEN), ("84.6%", GREEN), ("62.9%", GREEN), ("3", GREEN)],
], col_w=[1.8, 1.4, 1.5, 1.3, 1.6, 0.8], row_h=0.42, size=12, highlight={5}, left_cols=(0,))
text(s, 0.8, 4.0, 8.4, 0.9, [
    ("V4 的 CP、Faithfulness、AC 都最高，拒答最少；V2 的 CR 最高", {"bullet": True}),
    ("V3（只加摘要）多數指標反而比 V1 低，拒答增加到 11 題", {"bullet": True}),
], size=12, gap=4)
footnote(s, "70 題的平均；綠色為該欄最好。Faithfulness 不計 judge 失敗的題（66–68 題）。")
notes(s, """這是四個變體和 baseline 的分數。V4 的 Context Precision 79.0%、Faithfulness 和 Answer Correctness 都是最高，拒答只有 3 題；V2 的 Context Recall 最高，88.3%。
只加摘要的 V3 多數指標反而比 V1 低，拒答增加到 11 題。平均高不代表真的進步，接下來用成對比較看。""")
made["r_scores"] = s

# 28 pairwise: feature contributions
s = new_slide("各功能的貢獻：兩兩成對比較")
text(s, 0.8, 1.22, 8.4, 0.3, [("差值是個百分點，下面是 95% 信賴區間；黃底是顯著", {"size": 11, "color": MUTED})])
table(s, 0.8, 1.52, 8.4, [
    ["比較", "加入的功能", "Context Recall", "Context Precision", "Answer Correctness"],
    ["V1 vs baseline", "①②⑤", "−1.9\n[−12.6, +8.6]", "+4.6\n[−4.8, +13.7]", "−0.8\n[−9.2, +7.3]"],
    ["V2 vs V1", "reranker", ("+8.6\n[+0.7, +16.4]", GREEN), "+2.9\n[−4.9, +11.0]", "+2.8\n[−3.9, +9.8]"],
    ["V3 vs V1", "摘要", "−3.1\n[−12.9, +6.4]", "+1.4\n[−5.9, +9.0]", "−1.6\n[−9.4, +6.0]"],
    ["V3 vs V2", "摘要取代 reranker", ("−11.7\n[−21.7, −1.9]", RED), "−1.6\n[−11.0, +7.8]", "−4.3\n[−12.1, +3.2]"],
    ["V4 vs V2", "reranker 上加摘要", "−2.4\n[−11.0, +6.2]", "+7.0\n[−1.3, +15.1]", "+1.9\n[−5.1, +9.2]"],
    ["V4 vs V1", "reranker + 摘要", "+6.2\n[−3.6, +16.4]", ("+9.9\n[+1.8, +18.3]", GREEN), "+4.7\n[−2.9, +12.4]"],
], col_w=[1.5, 1.7, 1.75, 1.75, 1.7], row_h=0.44, size=11, head_size=10, left_cols=(0, 1))
text(s, 0.8, 4.65, 8.4, 0.45, [([("reranker 是唯一單獨就有顯著貢獻的功能；", {"bold": True}),
                                 ("摘要單獨加在 V1 上沒有幫助，加在 reranker 上 CP 多 7.0 個百分點", {})], {})], size=12)
notes(s, """把每一列看成加入的功能在現有基礎上的貢獻。reranker 是唯一單獨就有顯著貢獻的功能：V2 對 V1 的 CR 多 8.6 個百分點，信賴區間整段大於 0；反過來，用摘要取代 reranker，CR 顯著少 11.7。
摘要單獨加在 V1 上沒有幫助，但加在 reranker 上 CP 多 7.0 個百分點，兩者合起來對 V1 的 CP 顯著多 9.9。這個差別讓我好奇摘要是不是要配上 reranker 才有用，後面會驗證。""")
made["r_pairwise"] = s

# 29 vs baseline + 3 groups
s = new_slide("和 baseline 比：只有 V4 顯著進步")
text(s, 0.8, 1.22, 8.4, 0.3, [("差值是個百分點；括號是以集數重抽的 95% 信賴區間；右邊是 3 組各自的 CP 差", {"size": 11, "color": MUTED})])
table(s, 0.8, 1.52, 8.4, [
    ["版本", "Context Recall", "Context Precision", "Answer Correctness", "CP 三組"],
    ["V1", "−1.9\n[−14.7, +10.0]", "+4.6\n[−4.5, +13.0]", "−0.8\n[−8.7, +7.5]", "+10.1 / +1.2 / +2.2"],
    ["V2", "+6.7\n[−6.7, +19.1]", "+7.5\n[−3.8, +18.2]", "+1.9\n[−5.9, +10.4]", "+10.9 / −9.2 / +20.6"],
    ["V3", "−5.0\n[−16.9, +6.9]", "+5.9\n[−3.3, +14.1]", "−2.4\n[−9.9, +5.7]", "+10.3 / +0.7 / +6.5"],
    ["V4", "+4.3\n[−5.6, +15.0]", ("+14.5\n[+4.3, +23.3]", GREEN), "+3.9\n[−3.1, +10.9]", ("+12.8 / +5.7 / +25.0", GREEN)],
], col_w=[0.9, 1.85, 1.85, 1.85, 1.95], row_h=0.48, size=11, head_size=10, highlight={4})
text(s, 0.8, 4.1, 8.4, 1.0, [
    ([("V4 的 CP +14.5：", {"bold": True}), ("唯一信賴區間整段大於 0，三組都進步 → 在不同集數上都穩定", {})], {"bullet": True}),
    ([("累積效果：", {"bold": True}), ("V1 +4.6、reranker +2.9、摘要 +7.0，每步都小於約 ±9 的偵測門檻，加起來才看得出來", {})], {"bullet": True}),
    ([("V2 不穩：", {"bold": True}), ("CR、CP 在第 2 組都變差；CR 沒有一個版本顯著進步", {})], {"bullet": True}),
], size=11, gap=4)
notes(s, """選產品版本要和 baseline 比。V4 的 Context Precision 多 14.5 個百分點，是唯一信賴區間整段大於 0 的；三組分別是 +12.8、+5.7、+25.0，都是正的，代表效果在不同集數上都穩定。
它的進步是一步一步累積的：V1 多 4.6、reranker 多 2.9、摘要再多 7.0，每一步都小於 70 題能偵測的差距，單獨看都不顯著，加起來才超過門檻。
V2 雖然 CR 平均最高，但在第 2 組變差，效果不穩；CR 沒有任何版本顯著進步。""")
made["r_vs_base"] = s

# 30 ablation
s = new_slide("驗證：摘要要配上 reranker 才有用嗎？")
text(s, 0.8, 1.22, 8.4, 0.5, [("動機：摘要單獨加在 V1 上 CP 只多 1.4，加在 reranker 上卻多 7.0。假設：要讓 reranker 讀到摘要才有用。",
                              {"size": 11})])
table(s, 0.8, 1.75, 4.6, [
    ["條件", "候選來自", "reranker 讀摘要", "CR", "CP"],
    ["C1（V2 的選法）", "無摘要索引", "否", "89.8%", "72.9%"],
    ["C2", "無摘要索引", "是", "88.1%", "77.4%"],
    ["C3", "有摘要索引", "否", "86.0%", "76.4%"],
    ["C4（V4 的選法）", "有摘要索引", "是", "87.4%", "77.4%"],
], col_w=[1.25, 1.0, 0.95, 0.7, 0.7], row_h=0.38, size=10, head_size=9)
text(s, 0.8, 3.75, 4.6, 1.2, [
    ("只重跑檢索、只評 CR 和 CP；四個條件給 judge 的 context 都不放摘要", {"bullet": True, "size": 10, "color": MUTED}),
    ("C1、C4 重現實際 V2、V4 的選法：62、66 / 70 題完全相同", {"bullet": True, "size": 10, "color": MUTED}),
], gap=3)
box(s, 5.6, 1.75, 3.6, 3.15, fill=YELLOW_SOFT, line=None)
text(s, 5.75, 1.83, 3.35, 3.0, [
    ("結論：假設沒有被證實", {"bold": True, "size": 13, "color": DARK}),
    ("只讓 reranker 讀摘要（C2）或只把摘要放進索引（C3），CP 都多約 4 個百分點", {"bullet": True}),
    ("兩者都有（C4）也只多 4.6，不能相加", {"bullet": True}),
    ("所有差異都不顯著；摘要進索引讓 CR 略降 3.8", {"bullet": True}),
    ("V4 比 V2 多的 CP 7.0 ≈ 選到不同 chunk 4.6 + judge 看到摘要 1.6 + 執行間變動 0.8", {"bullet": True}),
], size=11, gap=5)
notes(s, """前一頁看到，摘要單獨加在 V1 上幾乎沒幫助，加在 reranker 上卻多 7 個百分點，所以我假設摘要要讓 reranker 讀到才有用，並做了一個 2 乘 2 的對照實驗。
兩個因素是：候選來自有沒有摘要的索引，以及 reranker 讀不讀得到摘要。四個條件給 judge 的 context 都不放摘要，只差在選到哪些 chunk。
結果假設沒有被證實：只讓 reranker 讀摘要，或只把摘要放進索引，CP 都多約 4 個百分點，兩者都有也只多 4.6，而且全部不顯著。V4 比 V2 多的 7 個百分點，大約可以拆成選到不同 chunk、judge 看到摘要文字、和執行之間的小變動三塊。
所以選 V4 的理由不變，但不能說原因是「摘要配上 reranker」。""")
made["r_ablation"] = s

# 31 refusals (retrieval)
s = new_slide("retrieval_opt 的拒答")
table(s, 0.8, 1.3, 8.4, [
    ["版本", "拒答", "檢索沒找到（CR 0%）", "答案在前 5 個 chunk 裡仍拒答"],
    ["baseline", "7", "5：q06、q28、q34、q40、q80", "2：q43、q49"],
    ["V1", "7", "3：q25、q28、q43", "4：q10、q14、q49、q77"],
    ["V2", "5", "1：q25", "4：q09、q10、q34、q77"],
    ["V3", "11", "6：q16、q28、q43、q49、q51、q60", "5：q03、q10、q11、q58、q77"],
    ["V4", "3", "2：q10、q75", "1：q49"],
], col_w=[1.1, 0.7, 3.4, 3.2], row_h=0.4, size=11, highlight={5}, left_cols=(0, 2, 3))
text(s, 0.8, 3.85, 8.4, 1.1, [
    ([("reranker 讓「檢索沒找到」的拒答從 5 題降到 1–2 題", {"bold": True})], {"bullet": True}),
    ("摘要單獨用時檢索失誤變多：V3 有 6 題沒找到", {"bullet": True}),
    ("q49 答案就在 chunk 裡，四個版本都拒答：這是生成端太保守，不是檢索的問題", {"bullet": True}),
], size=12, gap=4)
notes(s, """拒答依原因分兩類。檢索沒找到答案的拒答，reranker 讓它從 baseline 的 5 題降到 1 到 2 題。摘要單獨用時檢索失誤反而變多，V3 有 6 題沒找到。
另一類是答案就在 chunk 裡、qwen 還是拒答，例如 q49 在四個版本都這樣，這是生成端太保守，不是檢索能解決的。""")
made["r_refusal"] = s

# 32 decision
s = new_slide("決定：retrieval_opt = V4")
stat(s, 0.8, 1.35, 2.7, "64.6% → 79.0%", "Context Precision（+14.5，顯著）", color=GREEN, vsize=24)
stat(s, 3.65, 1.35, 2.7, "7 → 3", "拒答題數", vsize=24)
stat(s, 6.5, 1.35, 2.7, "+12.8 / +5.7 / +25.0", "CP 在三組都進步", vsize=20)
card(s, 0.8, 2.65, 4.1, 2.25, "為什麼選 V4", [
    ("唯一相對 baseline 顯著進步的版本", {"bullet": True}),
    ("三組集數都進步，效果穩定", {"bullet": True}),
    ("Faithfulness、AC 平均也最高，拒答最少", {"bullet": True}),
], num="✓", size=12)
card(s, 5.1, 2.65, 4.1, 2.25, "產品要付的成本", [
    ("上傳：每集十幾次 qwen 呼叫產生摘要", {"bullet": True}),
    ("提問：reranker 在 CPU 上每題多約 1.3 秒", {"bullet": True}),
    ("CR 沒有顯著進步（+4.3，區間跨過 0）", {"bullet": True}),
], num="$", size=12)
notes(s, """最後選 V4 當 retrieval_opt。它是唯一相對 baseline 顯著進步的版本，Context Precision 從 64.6% 到 79.0%，三組集數都進步，Faithfulness 和 Answer Correctness 的平均也最高，拒答從 7 題降到 3 題。
成本是上傳時每集多十幾次 qwen 呼叫產生摘要，提問時 reranker 每題多約 1.3 秒。要誠實說的是 Context Recall 沒有顯著進步。""")
made["r_decision"] = s

# 33 conclusion
s = new_slide("結論")
card(s, 0.8, 1.35, 4.1, 3.0, "成果", [
    ("完整的地端語音 RAG：上傳、背景轉錄、混合檢索、reranker、本機 LLM", {"bullet": True}),
    ("可重現的評估管線：RAGAS + 成對 bootstrap，結果全部進 git", {"bullet": True}),
    ("retrieval_opt = V4：CP +14.5 個百分點、拒答 7 → 3", {"bullet": True}),
], num="1", size=12)
card(s, 5.1, 1.35, 4.1, 3.0, "學到的事", [
    ("先定規則、凍結資料，再看結果", {"bullet": True}),
    ("看平均之前先看雜訊：1000 字元切段讓分數隨小改動洗牌", {"bullet": True}),
    ("小進步會累積：單步不顯著，合起來可以顯著", {"bullet": True}),
    ("假設要驗證：摘要配 reranker 的推測沒有成立", {"bullet": True}),
], num="2", size=12)
text(s, 0.8, 4.5, 8.4, 0.5, [([("限制：", {"bold": True}), ("只有 70 題，約 ±9 個百分點以下的差距測不出來；CR 沒有版本顯著進步。", {})], {})],
     size=12, color=MUTED)
notes(s, """總結。成果有三個：一個完整、全部跑在本機的語音 RAG 系統；一套可重現的評估管線；以及評估選出的 retrieval_opt V4，Context Precision 多 14.5 個百分點，拒答從 7 題降到 3 題。
學到的事：先定規則、凍結資料再看結果；看平均之前先看雜訊；小進步會累積；還有每個推測都要驗證，像摘要配 reranker 的推測就沒有成立。
限制是只有 70 題，小於大約 9 個百分點的差距測不出來。""")
made["conclusion"] = s

# ---------------------------------------------------------------- after Thank You (no "附錄" in titles)
a1 = new_slide("拒答的評分修正")
table(a1, 0.8, 1.35, 8.4, [
    ["情況", "例子", "修正前", "修正後"],
    ["拒答被拆成一條陳述，判為錯誤", "baseline q43、prompt q10、q14", "約 12%", "不變"],
    ["拒答拆不出陳述，被當成全對", "baseline q06、q28、q34、q40、q49、q80", "約 86%–88%", "約 11%–13%"],
], col_w=[2.8, 3.0, 1.3, 1.3], row_h=0.45, size=12, left_cols=(0, 1))
text(a1, 0.8, 2.95, 8.4, 2.0, [
    ("RAGAS 0.4.4 在回答拆不出陳述時，把事實分數設成 100%（「assume perfect match」）", {"bullet": True}),
    ("同一句拒答的分數取決於 judge 怎麼拆陳述，會讓「救回拒答」的變體吃虧", {"bullet": True}),
    ("規則：回答沒有陳述、標準答案有陳述時，事實分數算 0；等於原分數減 75 個百分點，不必重新呼叫 judge", {"bullet": True}),
], size=12, gap=6)
notes(a1, "補充：RAGAS 的一個評分問題和修正方式，寫進 spec 的事後修訂。")

a2 = new_slide("評分成本與快取")
stat(a2, 0.8, 1.4, 2.6, "~110 萬", "tokens／每個版本", vsize=26)
stat(a2, 3.7, 1.4, 2.6, "54%–64%", "輸入 token 命中 Groq prefix cache", vsize=26)
stat(a2, 6.6, 1.4, 2.6, "4–5 分", "付費 key，16 個 worker 並行", vsize=26)
text(a2, 0.8, 2.75, 8.4, 2.3, [
    ([("Groq prefix caching：", {"bold": True}), ("RAGAS 的 prompt 依序是指標說明、JSON schema、範例、本題輸入，前三段固定，同一指標的請求開頭都能命中", {})], {"bullet": True}),
    ([("本機雜湊快取：", {"bold": True}), ("每題分檢索、Faithfulness、Answer Correctness 三組，以 SHA-256 當 key；輸入沒變就不重評，中斷可續跑", {})], {"bullet": True}),
    ([("免費 key 輪替：", {"bold": True}), ("8 把免費 key 輪流、一次一個請求；付費 key 另一套程式全速跑", {})], {"bullet": True}),
], size=12, gap=6)
notes(a2, "補充：評分的成本和兩層快取。")

a3 = new_slide("刪廣告偵測器的三個版本")
table(a3, 0.8, 1.35, 8.4, [
    ["版本", "做法", "doordash 試跑", "問題"],
    ["第 1 版", "每一段都交給 qwen 逐句判斷", "刪 81 句，誤刪正文約 25 句", "誤刪故事內容"],
    ["第 2 版", "只送含推銷用語的段落；prompt 明說故事不算", "刪 28 句，誤刪 1 句", "口播跨段，中間段落漏刪"],
    ["第 3 版", "口播用規則切（開頭句型到 .com/acquired），其餘交給 qwen", "整段口播刪除", "規則沒切到的殘段"],
], col_w=[0.9, 3.4, 2.1, 2.0], row_h=0.5, size=11, left_cols=(0, 1, 2, 3))
text(a3, 0.8, 3.55, 8.4, 1.5, [
    ("ASR 稿裡的廣告是動態插入的：27 集大多是同樣 4 段口播，同一段文字在索引裡重複二十幾次", {"bullet": True}),
    ("不能用凍結的廣告區段刪：那是拿參考稿比對出來的，等於偷看答案", {"bullet": True}),
], size=12, gap=6)
notes(a3, "補充：刪廣告的偵測器怎麼演進。")

a4 = new_slide("送給 judge 的請求格式")
box(a4, 0.8, 1.3, 5.2, 3.65, fill=ROW_ALT)
text(a4, 0.95, 1.38, 4.95, 3.5, [
    ("POST api.groq.com/openai/v1/chat/completions", {"bold": True, "size": 10, "color": DARK}),
    ('{ "model": "openai/gpt-oss-120b",', {"size": 9}),
    ('  "messages": [', {"size": 9}),
    ('    { "role": "system", "content": "…return JSON matching this json_schema: {…}" },', {"size": 9}),
    ('    { "role": "user", "content": "<指標說明>', {"size": 9}),
    ('       <輸出 JSON schema>', {"size": 9}),
    ('       --------EXAMPLES----------- <few-shot 範例>', {"size": 9}),
    ('       Now perform the same with the following input', {"size": 9}),
    ('       input: {question, context, answer}  Output:" } ],', {"size": 9}),
    ('  "temperature": 0.0, "top_p": 0.1, "max_tokens": 4096,', {"size": 9}),
    ('  "reasoning_effort": "low",', {"size": 9}),
    ('  "response_format": { "type": "json_object" } }', {"size": 9}),
], gap=1)
text(a4, 6.2, 1.3, 3.0, 3.65, [
    ("system 訊息是 instructor 加的，要求照 schema 回 JSON", {"bullet": True}),
    ("user 訊息是 RAGAS 組的四段：說明、schema、範例、本題輸入", {"bullet": True}),
    ("max_tokens 4096：gpt-oss 會把 token 花在推理上，RAGAS 預設的 1024 會截斷", {"bullet": True}),
    ("top_p 0.1 是 RAGAS 的預設值", {"bullet": True}),
    ("每題 11 次呼叫：CP 5、CR 1、Faithfulness 2、AC 3", {"bullet": True}),
], size=11, gap=5)
notes(a4, "補充：實際送給 Groq 的請求格式，用假的 transport 攔下來記錄，沒有真的送出。")

a5 = new_slide("評分總表：九個版本")
nine = [("baseline", 81.7, 64.6, 81.2, 59.0, 7, "data_opt"), ("prompt", 80.6, 62.8, 81.1, 61.1, 6, ""),
        ("llm", 81.0, 64.1, 84.3, 56.3, 7, ""), ("prompt_llm", 76.7, 59.2, 84.7, 57.5, 4, ""),
        ("adcut", 78.3, 65.4, 79.6, 56.5, 9, ""), ("V1", 79.8, 69.1, 80.5, 58.2, 7, ""),
        ("V2", 88.3, 72.1, 81.7, 61.0, 5, ""), ("V3", 76.7, 70.5, 75.1, 56.7, 11, ""),
        ("V4", 86.0, 79.0, 84.6, 62.9, 3, "retrieval_opt")]
best = [max(r[k] for r in nine) for k in range(1, 5)]
rows9 = [["版本", "Context Recall", "Context Precision", "Faithfulness", "Answer Correctness", "拒答", "選為"]]
for r in nine:
    rows9.append([r[0]] + [(P(r[k]), GREEN) if r[k] == best[k - 1] else P(r[k]) for k in range(1, 5)] + [str(r[5]), r[6]])
table(a5, 0.8, 1.3, 8.4, rows9, col_w=[1.3, 1.2, 1.3, 1.1, 1.4, 0.6, 1.5], row_h=0.34, size=11, head_size=10,
      highlight={1, 9})
footnote(a5, "70 題的平均；綠色為該欄最高。上面五列是 data_opt 的實驗，下面四列是 retrieval_opt 的變體。")
notes(a5, "補充：兩個階段所有版本的分數放在一起。")

a6 = new_slide("data_opt：各版本在三組的平均")
table(a6, 0.8, 1.3, 8.4, [
    ["變體", "Context Recall", "Context Precision", "Answer Correctness"],
    ["baseline", "71.5 / 91.3 / 82.6", "61.6 / 74.6 / 57.7", "51.0 / 71.9 / 54.6"],
    ["prompt", "80.9 / 82.6 / 78.3", "60.5 / 67.8 / 60.3", "52.7 / 70.1 / 60.8"],
    ["llm", "69.4 / 91.3 / 82.6", "67.0 / 62.0 / 63.1", "51.2 / 70.8 / 47.3"],
    ["prompt_llm", "69.4 / 87.0 / 73.9", "58.4 / 61.7 / 57.6", "49.6 / 66.0 / 57.1"],
    ["adcut", "77.8 / 85.5 / 71.7", "67.3 / 78.4 / 50.5", "49.8 / 65.3 / 54.6"],
], col_w=[1.5, 2.3, 2.3, 2.3], row_h=0.42, size=11)
footnote(a6, "單位 %，依序是第 1、2、3 組。組和組之間的差異，比變體之間的差異大很多。")
notes(a6, "補充：data_opt 各變體在三組集數上的平均。")

# ASR VAD segmentation (faster-whisper 1.2.1 batched defaults, read from its vad.py / transcribe.py)
v1 = new_slide("ASR 模型選型：VAD 切段")
text(v1, 0.8, 1.22, 8.4, 0.3, [
    ([("使用基於深度學習的 Silero VAD v6", {"bold": True}), ("（faster-whisper 內建，CPU 執行）。16 kHz 音訊，每 512 samples（32 ms）一個 frame，前面接上前一段的 64 samples（4 ms）當上下文", {})], {}),
], size=11)
flow = [("36 ms 音訊", "32 ms + 前 4 ms"), ("STFT", "轉成頻譜"), ("CNN encoder", "抽頻譜特徵"),
        ("LSTM", "有記憶，接前文"), ("語音機率", "0～1，每 32 ms")]
for i, (h, b) in enumerate(flow):
    x = 0.8 + i * 1.72
    node(v1, x, 1.78, 1.5, 0.78, h, b, fill=YELLOW_SOFT if i == 4 else WHITE)
    if i < len(flow) - 1:
        arrow(v1, x + 1.52, 2.17, x + 1.7, 2.17)
text(v1, 0.8, 2.72, 4.9, 0.3, [("CNN 從頻譜學出的人聲線索", {"bold": True, "size": 11, "color": DARK})])
table(v1, 0.8, 3.0, 4.9, [
    ["人聲的線索", "頻譜上看起來像"],
    ["母音有基頻和諧波", "等間距的橫條紋"],
    ["共振峰（formant）", "幾條較亮的能量帶"],
    ["子音（s、f、t）", "高頻的雜訊塊"],
    ["音節的節奏（每秒約 4～5 個）", "能量隨時間規律起伏"],
    ["噪音、音樂", "平坦的雜訊，或很穩定的長音"],
], col_w=[2.45, 2.45], row_h=0.3, size=10, head_size=10, left_cols=(0, 1))
footnote(v1, "特徵是 CNN 自己學出來的，表格是幫助理解的對照；選型實測、產品、評估都用同一組參數")
box(v1, 6.0, 2.72, 3.2, 1.85, fill=ROW_ALT, line=None)
text(v1, 6.12, 2.8, 3.0, 1.75, [
    ("機率 → 語音段落", {"bold": True, "size": 11, "color": DARK}),
    ("機率 ≥ 0.5 才開始一段語音", {"bullet": True}),
    ("進入語音後，要 < 0.35 才算靜音", {"bullet": True}),
    ("靜音要連續 160 ms 才真的切開", {"bullet": True}),
    ("每段最長 30 秒；相鄰段落合併後，每 16 段一批送進 Whisper", {"bullet": True}),
], size=10, gap=4)
notes(v1, """補充：ASR 前面的 VAD 怎麼切段。用的是 faster-whisper 內建的 Silero VAD v6，是一個基於深度學習的小模型，在 CPU 上跑。
音訊是 16 kHz，每 512 個取樣點、也就是 32 毫秒算一個 frame，前面再接上前一段的 64 個取樣點、4 毫秒當上下文，所以每次送進模型的是 36 毫秒。
這 36 毫秒先經過 STFT 轉成頻譜，再由 CNN encoder 抽出頻譜特徵。這些特徵是模型自己學出來的，左下的表格是幫助理解的對照，例如母音在頻譜上是等間距的諧波條紋、子音是高頻的雜訊塊。
特徵再送進 LSTM。LSTM 有記憶，會參考前面聽到的內容，每 32 毫秒輸出一個 0 到 1 的語音機率。
最後用兩個門檻把機率變成段落：機率到 0.5 才開始一段語音，進入語音後要低於 0.35 才算靜音，而且靜音要連續 160 毫秒才真的切開。每段最長 30 秒，剛好是 Whisper 一次能處理的長度。""")

v2 = new_slide("ASR 模型選型：VAD 方法比較")
table(v2, 0.8, 1.3, 8.4, [
    ["VAD 方法", "原理", "優點", "缺點"],
    ["Short-time energy", "每一小段音訊的能量超過門檻就算語音", "計算最簡單、即時", "背景音樂、雜音也有能量，容易誤判；門檻要依環境調"],
    ["MFCC + GMM", "抽 MFCC 特徵，用「語音」和「非語音」兩個 GMM 比較哪個機率高", "傳統統計方法，比單一門檻穩", "特徵是人工設計的；遇到沒看過的噪音，泛化差"],
    ["Silero VAD\n（本專案）", "CNN 從頻譜學特徵，LSTM 接前文，每 32 ms 輸出語音機率", "抗噪、跨語言；CPU 就能即時跑；faster-whisper 內建", "特徵不可解釋；門檻仍要設定"],
    ["FSMN-VAD", "阿里巴巴 FunASR 的 VAD，用 FSMN（前饋序列記憶網路）建模時間序列", "神經網路、適合串流；中文場景成熟", "主要搭配 FunASR 使用；英文和 faster-whisper 的整合較少"],
], col_w=[1.5, 2.8, 2.0, 2.1], row_h=0.66, size=10, head_size=11, left_cols=(0, 1, 2, 3), bold_cols=(0,), highlight={3})
v2.shapes[-1].table.rows[0].height = Inches(0.4)
text(v2, 0.8, 4.5, 8.4, 0.5, [
    ([("選 Silero 的原因：", {"bold": True}), ("podcast 有片頭音樂、廣告和背景音，需要抗噪；faster-whisper 內建，不用另外整合，ASR 選型的三個模型也能吃同一批段落", {})], {}),
], size=11)
notes(v2, """補充：幾種 VAD 方法的比較。
最簡單的是短時能量：一小段音訊的能量超過門檻就算語音，但背景音樂和雜音也有能量，很容易誤判。
傳統的統計方法是 MFCC 加 GMM：先抽人工設計的 MFCC 特徵，再用語音和非語音兩個 GMM 比機率，比單一門檻穩，但遇到沒看過的噪音就不準。
Silero 和 FSMN 都是神經網路。Silero 用 CNN 加 LSTM，抗噪而且跨語言；FSMN-VAD 是阿里巴巴 FunASR 的，用前饋序列記憶網路，中文場景很成熟。
我們選 Silero，因為 podcast 有片頭音樂、廣告和背景音，需要抗噪；而且 faster-whisper 內建，不用另外整合，ASR 選型時三個模型也能吃同一批段落，比較才公平。""")

# live system test with the V4 defaults (findings: 「產品實測：V4 成為預設值之後」)
t1 = new_slide("系統實測：上傳與提問的時間")
stat(t1, 0.8, 1.25, 2.6, "96 分鐘", "FTX 那一集（27 集裡倒數第二短）", vsize=24)
stat(t1, 3.7, 1.25, 2.6, "300 秒", "上傳到可以提問", vsize=24)
stat(t1, 6.6, 1.25, 2.6, "9.8 秒", "一般提問的回應時間", vsize=24)
text(t1, 0.8, 2.35, 4.6, 0.3, [("上傳階段", {"bold": True, "size": 12, "color": DARK})])
table(t1, 0.8, 2.65, 4.6, [
    ["步驟", "時間"],
    ["載入 turbo、解碼音檔", "8.5 秒"],
    ["ASR（VAD 加轉錄，GPU）", "55.0 秒"],
    ["每集摘要（qwen 呼叫 9 次）", ("224.6 秒", RED)],
    ["embedding、寫入 Qdrant", "12.0 秒"],
    ["合計", "300.1 秒"],
], col_w=[3.3, 1.3], row_h=0.33, size=11, highlight={5})
text(t1, 5.7, 2.35, 3.5, 0.3, [("提問階段", {"bold": True, "size": 12, "color": DARK})])
table(t1, 5.7, 2.65, 3.5, [
    ["題目", "回應時間"],
    ["第 1 題（含載入 reranker）", "23.0 秒"],
    ["第 2 題", "9.8 秒"],
], col_w=[2.4, 1.1], row_h=0.33, size=11)
text(t1, 5.7, 3.75, 3.5, 1.3, [
    ("280 個 chunk，內文 43–400 字元（平均 343）；加上 321 字元的集名和摘要", {"bullet": True}),
    ("web 載入 reranker 後約 1.1 GiB（上限 3 GiB）", {"bullet": True}),
], size=11, gap=4)
footnote(t1, "RTX 5060 8GB；qwen3:8b 在主機的 Ollama；重啟後第一次上傳和提問。單次實測，不是評估。")
notes(t1, """補充：retrieval_opt V4 改成產品預設值之後，在 Docker 裡實際上傳一集、問兩題的時間。
測的是 FTX 那一集，96 分鐘，是 27 集裡倒數第二短的。上傳到可以提問總共 300 秒，其中最慢的是每集摘要：qwen 要呼叫 9 次，花了 224.6 秒，約占四分之三；ASR 只要 55 秒。
切出 280 個 chunk，內文最長 400 字元，每個前面再加上 321 字元的集名和摘要。
提問的部分，第一題 23 秒，因為要先在 CPU 上載入 reranker；之後一般提問約 10 秒。web 容器載入 reranker 後用約 1.1 GiB 記憶體，所以上限從 1.5G 調到 3G。""")

# RAGAS metrics, one slide each, with worked examples (findings: 「RAG 指標」)
m1 = new_slide("Context Precision：Precision@k 與 v_k")
text(m1, 0.8, 1.25, 8.4, 0.35, [
    ([("實例 q23（V4）：", {"bold": True}), ("「What was a key strength of Hiroshi Yamauchi?」judge 逐一判斷 5 個 chunk 有沒有用", {})], {}),
], size=12)
table(m1, 0.8, 1.7, 5.4, [
    ["名次 k", "v_k（有用？）", "前 k 名有用數", "Precision@k", "Precision@k × v_k"],
    ["1", "1", "1", "1/1 = 100%", ("100%", GREEN)],
    ["2", "0", "1", "1/2 = 50%", "0"],
    ["3", "1", "2", "2/3 = 66.7%", ("66.7%", GREEN)],
    ["4", "1", "3", "3/4 = 75%", ("75%", GREEN)],
    ["5", "0", "3", "3/5 = 60%", "0"],
    ["合計", "3", "", "", "241.7%"],
], col_w=[0.8, 1.15, 1.15, 1.15, 1.15], row_h=0.36, size=11, highlight={6})
box(m1, 6.5, 1.7, 2.7, 2.52, fill=ROW_ALT, line=None)
text(m1, 6.62, 1.78, 2.5, 2.4, [
    ("公式", {"bold": True, "size": 12, "color": DARK}),
    ("Precision@k = 前 k 名有用數 ÷ k", {"size": 11}),
    ("v_k = 第 k 名的判定，有用 1、沒用 0", {"size": 11}),
    ("CP = Σ(Precision@k × v_k) ÷ 有用的 chunk 數", {"size": 11, "bold": True}),
    ([("本例：241.7% ÷ 3 = ", {}), ("80.6%", {"bold": True, "color": GREEN})], {"size": 12}),
], gap=6)
text(m1, 0.8, 4.4, 8.4, 0.65, [
    ("只在有用的名次（v_k = 1）累加，所以 CP 看的是「有用的 chunk 排得多前面」：同樣 3 個有用的排在第 3、4、5 名，CP 只有 (1/3 + 2/4 + 3/5) ÷ 3 = 47.8%；5 個都沒用時 CP = 0%", {"bullet": True}),
], size=11)
notes(m1, """Context Precision 的算法。judge 對 5 個 chunk 各判一次有沒有用，v_k 就是第 k 名的判定，有用是 1、沒用是 0。
Precision@k 是前 k 名裡有用的比例。CP 只在有用的名次累加 Precision@k，也就是乘上 v_k，最後除以有用的 chunk 數。
這是 q23 在 V4 的實際判定：1、0、1、1、0。第 1、3、4 名有用，Precision@k 分別是 100%、66.7%、75%，加起來 241.7%，除以 3 得到 80.6%，和 RAGAS 算出來的一樣。
同樣 3 個有用的 chunk 如果排在第 3 到第 5 名，CP 只有 47.8%。所以 CP 衡量的是排序，reranker 主要就是提升這個指標。""")

m2 = new_slide("Context Recall：標準答案拆成陳述")
text(m2, 0.8, 1.25, 8.4, 0.3, [("公式：CR = 找得到依據的陳述數 ÷ 標準答案的陳述總數（judge 先把標準答案拆成陳述）", {"bold": True, "size": 12, "color": DARK})])
text(m2, 0.8, 1.7, 4.3, 0.3, [("RAGAS prompt 的範例（Einstein）", {"size": 11, "color": MUTED})])
table(m2, 0.8, 2.0, 4.3, [
    ["judge 拆出的陳述", "attributed"],
    ["生於 1879 年 3 月 14 日的德裔理論物理學家", ("1", GREEN)],
    ["獲得 1921 年諾貝爾物理學獎", ("1", GREEN)],
    ["1905 年發表 4 篇論文", ("0", RED)],
    ["1895 年搬到瑞士", ("0", RED)],
], col_w=[3.3, 1.0], row_h=0.34, size=11)
text(m2, 0.8, 3.85, 4.3, 0.3, [([("CR = 2 ÷ 4 = ", {}), ("50%", {"bold": True})], {})], size=12)
box(m2, 5.4, 1.7, 3.8, 2.95, fill=ROW_ALT, line=None)
text(m2, 5.55, 1.78, 3.55, 2.8, [
    ("這個專案：分母幾乎都是 1", {"bold": True, "size": 12, "color": DARK}),
    ("標準答案（human_answer）很短：70 題裡 57 題（81.4%）只有一句，中位數 5.5 個英文字", {"bullet": True, "size": 11}),
    ("9 個版本 × 70 題的 CR 判定裡，79.6% 只拆成 1 條陳述，分母就是 1", {"bullet": True, "size": 11}),
    ("所以每題的 CR 幾乎只有 0% 或 100%：答案在不在 5 個 chunk 裡", {"bullet": True, "size": 11}),
    ([("實例 q23：", {"bold": True}), ("「Hiroshi Yamauchi was very good at spotting games that consumers would love to play.」→ 1 條、找得到 → CR = 1 ÷ 1 = 100%", {})], {"bullet": True, "size": 11}),
], gap=5)
notes(m2, """Context Recall 看的是標準答案有幾成能在檢索到的 chunk 裡找到依據。judge 先把標準答案拆成一句一句的陳述，再逐條判斷 attributed 是 1 還是 0。
左邊是 RAGAS prompt 裡的範例：Einstein 的答案拆成 4 條，前兩條 context 裡有，後兩條沒有，所以 CR 是 2 除以 4，50%。
這個專案的標準答案很短，70 題裡有 57 題只有一句，judge 的判定裡有將近八成只拆成 1 條，分母就是 1。所以每題的 CR 幾乎只有 0% 或 100%，等於在問：答案有沒有被檢索到。平均 CR 就接近「答案被檢索到的題目比例」。""")

m3 = new_slide("Faithfulness：回答有沒有根據 chunk")
text(m3, 0.8, 1.25, 8.4, 0.3, [("公式：Faithfulness = 能從 chunk 直接推得的陳述數 ÷ 回答的陳述總數（不看標準答案）", {"bold": True, "size": 12, "color": DARK})])
card(m3, 0.8, 1.7, 4.0, 1.5, "第 1 步：拆陳述", [
    ("把 qwen 的回答拆成不含代名詞的獨立陳述", {"bullet": True}),
    ("RAGAS 範例：Einstein 的 2 句話拆成 4 條，「He」都換成「Albert Einstein」", {"bullet": True}),
], num="1", size=11)
card(m3, 0.8, 3.35, 4.0, 1.65, "第 2 步：逐條判斷", [
    ("每條陳述能不能從 5 個 chunk 直接推得，verdict 1 或 0", {"bullet": True}),
    ("回答拆不出陳述（例如拒答）→ 0 ÷ 0，那題不計", {"bullet": True}),
], num="2", size=11)
text(m3, 5.1, 1.7, 4.1, 0.3, [("RAGAS prompt 的範例（學生 John）", {"size": 11, "color": MUTED})])
text(m3, 5.1, 1.98, 4.1, 0.5, [("context：John 在 XYZ 大學念資工，修資料結構、演算法、資料庫，是很用功的學生", {"size": 10})])
table(m3, 5.1, 2.5, 4.1, [
    ["陳述", "verdict"],
    ["John 主修生物", ("0", RED)],
    ["John 修了人工智慧的課", ("0", RED)],
    ["John 是很認真的學生", ("1", GREEN)],
    ["John 有兼職工作", ("0", RED)],
], col_w=[3.1, 1.0], row_h=0.32, size=11)
text(m3, 5.1, 4.2, 4.1, 0.8, [
    ([("Faithfulness = 1 ÷ 4 = ", {}), ("25%", {"bold": True})], {"size": 12}),
    ("實例 q01（V4）：回答拆成 2 條（上市日期、每股 68 美元），chunk 都有 → 2 ÷ 2 = 100%", {"size": 10, "color": MUTED}),
], gap=3)
notes(m3, """Faithfulness 看的是 qwen 的回答有沒有根據 chunk，有沒有自己編。它不看標準答案。
judge 呼叫兩次。第一次把回答拆成獨立的陳述，代名詞要換成名字，例如 RAGAS 範例把 Einstein 的兩句話拆成 4 條。第二次逐條判斷能不能從 chunk 直接推得。
右邊是 RAGAS prompt 裡的範例：context 說 John 念資工、很用功。4 條陳述裡只有「很認真的學生」推得到，主修生物、修 AI、有兼職都推不到，所以是 1 除以 4，25%。
要注意 Faithfulness 只檢查有沒有根據 chunk，不檢查 chunk 對不對；逐字稿拼錯時 qwen 照著寫，Faithfulness 還是滿分。拒答拆不出陳述時是 0 除以 0，那一題不計。""")

m4 = new_slide("Answer Correctness 怎麼算")
text(m4, 0.8, 1.25, 8.4, 0.3, [("公式：AC = 0.75 × 事實 F1 ＋ 0.25 × 語意相似度（bge-small 向量的 cosine）", {"bold": True, "size": 12, "color": DARK})])
text(m4, 0.8, 1.62, 5.0, 0.3, [("RAGAS prompt 的範例：太陽靠什麼發光、主要功能是什麼", {"size": 11, "color": MUTED})])
table(m4, 0.8, 1.92, 5.0, [
    ["分類", "陳述", "數量"],
    [("TP", GREEN), "太陽的主要功能是為太陽系提供光", "1"],
    [("FP", RED), "太陽靠核分裂（fission）發電（標準答案是核融合）", "1"],
    [("FN", RED), "核融合、釋放能量、提供熱和光、影響氣候、驅動天氣洋流", "5"],
], col_w=[0.6, 3.7, 0.7], row_h=0.5, size=11, left_cols=(1,))
text(m4, 0.8, 4.05, 5.0, 0.9, [
    ("judge 把回答拆成 2 條、標準答案拆成 5 條，再分成 TP、FP、FN", {"bullet": True}),
    ("專案的修正：回答拆不出陳述（拒答）時，事實 F1 算 0%，不採用 RAGAS 的 100%", {"bullet": True}),
], size=11, gap=4)
box(m4, 6.1, 1.62, 3.1, 3.0, fill=ROW_ALT, line=None)
text(m4, 6.22, 1.7, 2.9, 2.85, [
    ("實際計算", {"bold": True, "size": 12, "color": DARK}),
    ("precision = TP ÷ (TP + FP) = 1/2 = 50%", {"size": 11}),
    ("recall = TP ÷ (TP + FN) = 1/6 = 16.7%", {"size": 11}),
    ("F1 = 2 × 50% × 16.7% ÷ (50% + 16.7%) = 25.0%", {"size": 11}),
    ("語意相似度 = 90.0%（用專案的 bge-small 算）", {"size": 11}),
    ([("AC = 0.75 × 25.0% + 0.25 × 90.0% = ", {}), ("41.2%", {"bold": True})], {"size": 12}),
    ("相似度很高但答案是錯的：所以事實 F1 占 75%", {"size": 10, "color": MUTED}),
], gap=6)
notes(m4, """Answer Correctness 比對 qwen 的回答和標準答案。judge 呼叫三次：拆回答的陳述、拆標準答案的陳述，再把兩邊分成 TP、FP、FN。TP 是回答裡有、標準答案也支持的；FP 是回答裡有、標準答案不支持的；FN 是標準答案有、回答漏掉的。
這是 RAGAS prompt 裡的範例：問太陽的能量來源和功能。回答說核分裂，這是錯的，算 FP；說提供光，算 TP；標準答案的 5 條裡有 5 條沒被涵蓋，算 FN。
precision 是 1/2，50%；recall 是 1/6，16.7%；F1 是 25%。語意相似度我用專案的 bge-small 實際算，是 90%。所以 AC 是 0.75 乘 25% 加 0.25 乘 90%，41.2%。
這個例子也說明為什麼事實 F1 要占 75%：錯的答案和標準答案講的是同一個主題，語意相似度還是很高。另外，回答拆不出陳述時 RAGAS 會當成全對，我們改成算 0%。""")

m5 = new_slide("陳述拆多細，由 judge 自己決定")
text(m5, 0.8, 1.25, 8.4, 0.55, [
    ("CR、Faithfulness 和 AC 的事實 F1 都要先拆陳述。拆多細是 judge LLM 照 prompt 自己決定的，沒有固定字數，所以換 judge 模型或重跑，句數可能不一樣，這是分數變動的來源之一。", {"size": 12}),
])
table(m5, 0.8, 1.95, 8.4, [
    ["觀察（9 個版本 × 70 題的 judge 回覆）", "結果"],
    ["同一句標準答案，CR 和 AC 的 prompt 拆出的句數不同", "628 次裡 244 次（38.9%）"],
    ["例：q01「December 9,2020 at $68 per share」", "CR 拆 1 條、AC 拆 2 條"],
    ["輸入完全相同（AC 拆標準答案），9 次執行的句數不一致", "70 題裡 9 題，例：q11 6 或 8 條"],
    ["同一個 qwen 回答、同一個 prompt（Faithfulness 和 AC 第 1 步）", "628 次裡 69 次（11.0%）句數不同"],
], col_w=[5.4, 3.0], row_h=0.44, size=11, left_cols=(0, 1))
text(m5, 0.8, 4.3, 8.4, 0.8, [
    ("句數直接改變分母：同樣涵蓋 2 條，標準答案拆成 3 條時 recall = 66.7%，拆成 5 條時只有 40.0%", {"bullet": True}),
    ("我們的做法：固定 judge（gpt-oss-120b、temperature 0）、快取 judge 回覆，所有版本用同一把尺做成對比較", {"bullet": True}),
], size=11, gap=5)
notes(m5, """最後要強調一點：CR、Faithfulness 和 AC 的事實 F1，第一步都是讓 judge 把文字拆成陳述。拆多細沒有固定字數，是 judge 照 prompt 自己決定的。所以換 judge 模型，甚至同一個模型重跑，句數都可能不一樣，這是分數會變動的來源之一。
我從 9 個版本、70 題的 judge 回覆統計。同一句標準答案，CR 的 prompt 和 AC 的 prompt 拆出的句數有 38.9% 不同，例如 q01 的「December 9,2020 at $68 per share」，CR 拆成 1 條，AC 拆成 2 條。
就算輸入完全一樣，temperature 0，9 次執行裡也有 9 題句數不一致，例如 q11 有時 6 條、有時 8 條。同一個回答用同一個 prompt 拆兩次，也有 11% 句數不同。
句數會直接改變分母。所以我們固定 judge、快取回覆，而且所有版本用成對比較，不拿不同 judge 的分數互比。""")

appendix = [v1, v2, t1, m1, m2, m3, m4, m5, a1, a2, a3, a4, a5, a6]
# ---------------------------------------------------------------- assemble (v3)
DIVIDERS = {
    15: dict(title="碩論&會議文章", sub=["基於自我介紹任務與圖片描述任務之", "輕度認知功能障礙檢測:使用語音與語言學特徵"]),
    23: dict(kicker=["Experiment 1:"], title="MMSE-based and MoCA-based Classification", title_size=30, lines=2),
    36: dict(kicker=["國際會議文章", "Experiment 2:"], title="Cross Corpus Comparison", title_size=30),
    46: dict(title="個人專案", sub=["Make + Dify", "台股盤前資訊自動化系統"]),
    53: dict(title="Thank You!", title_size=44),
    69: dict(num="6", title="Conclusion"),
    73: dict(num="7", title="Future Work"),
    78: dict(num="4", title="Methodology"),
    91: dict(title="Automatic Feature Selection", title_size=30),
    105: dict(title="Thank You!", title_size=44),
}
all_text = lambda sl: " ".join(sh.text_frame.text for sh in sl.shapes if sh.has_text_frame).replace(" ", "")
new_div = {}
for n, kw in DIVIDERS.items():
    assert kw["title"].replace(" ", "") in all_text(old[n]), (n, kw["title"])
    new_div[n] = divider(src=old[n], **kw)

body = lambda n: new_div.get(n, old[n])
for n in range(1, len(slides) + 1):
    if n not in DIVIDERS and not 3 <= n <= 14:
        restyle(old[n])

PROJECT_ORDER = ["p_cover", "overview", "arch_ingest", "arch_query", "method", "roadmap", "dataset", "asr1", "asr2",
                 "models", "arch_design", "metrics_asr", "ragas", "ragas_calc", "stats", "baseline", "data_exps", "rule1", "rule2", "refusal",
                 "reshuffle", "groups", "data_decision", "r_problem", "r_strategy", "r_variants", "r_scores",
                 "r_pairwise", "r_vs_base", "r_ablation", "r_refusal", "r_decision", "conclusion"]
order = [old[1], old[2]] + [made[k] for k in PROJECT_ORDER]
order += [body(n) for n in range(15, 54)]  # up to and including Thank You
order += appendix
order += [body(n) for n in range(54, len(slides) + 1)]

for sl in order:  # one background for the whole deck
    sl.background.fill.solid()
    sl.background.fill.fore_color.rgb = WHITE

sld_ids = prs.slides._sldIdLst
by_slide = {s.slide_id: el for el, s in zip(list(sld_ids), prs.slides)}
order_ids = [s.slide_id for s in order]
keep_ids = set(order_ids)
dropped = [s for s in prs.slides if s.slide_id not in keep_ids]
assert all(s in slides for s in dropped), "a slide made here is missing from the order"
drop_parts = [s.part for s in dropped]
for el in list(sld_ids):
    sld_ids.remove(el)
for sid in order_ids:
    sld_ids.append(by_slide[sid])
for part in drop_parts:
    rid = next(r for r, rel in prs.part.rels.items() if rel.target_part is part)
    prs.part.drop_rel(rid)

prs.save(OUT)
print(f"saved {OUT}: {len(order)} slides; project = slides 3..{2 + len(PROJECT_ORDER)}; "
      f"after Thank You: {len(appendix)} extra slides")
