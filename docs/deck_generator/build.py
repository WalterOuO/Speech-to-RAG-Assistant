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

# ---------------------------------------------------------------- slides
old = {i + 1: s for i, s in enumerate(slides)}

# P0 project cover (rebuilds the user's slide 3 in the divider style)
made["p_cover"] = divider("個人專案", sub=["RAG + SDD + TDD", "地端新聞語音 RAG 系統"])
notes(made["p_cover"], "第二部分是我的個人專案：地端新聞語音 RAG 系統，用 SDD 和 TDD 的方式開發。")

# A1 architecture: upload and indexing (replaces the user's slide 4 picture)
s = new_slide("系統架構：上傳與建索引")
row1 = [("使用者", "上傳音檔"), ("Streamlit", "前端 :8501"), ("FastAPI", "POST /upload\n:8002"),
        ("Redis", "工作佇列 :6379"), ("Celery worker", "背景執行（GPU）")]
for i, (h, b) in enumerate(row1):
    x = 0.8 + i * 1.72
    node(s, x, 1.4, 1.5, 0.9, h, b)
    if i < 4:
        arrow(s, x + 1.52, 1.85, x + 1.7, 1.85)
row2 = [("Qdrant", "dense + sparse 向量\n:6333", WHITE),
        ("向量化", "bge-small-en-v1.5（dense）\n+ BM25（sparse）", WHITE),
        ("切段", "1000 字元、重疊 20 字元\nV2：句子切段 400 + 集名", YELLOW_SOFT),
        ("ASR", "faster-whisper large-v3-turbo\nVAD 切段、batch 16", WHITE)]
for i, (h, b, f) in enumerate(row2):
    x = 0.8 + i * 2.17
    node(s, x, 2.75, 1.95, 1.05, h, b, fill=f)
    if i > 0:
        arrow(s, x - 0.02, 3.27, x - 0.2, 3.27)
arrow(s, 8.29, 2.32, 8.29, 2.73)
box(s, 0.8, 4.1, 8.4, 0.75, fill=WHITE)
text(s, 0.95, 4.16, 8.1, 0.65, [
    ([("轉錄狀態：", {"bold": True}), ("存在 SQLite，前端用 GET /status/{檔名} 查進度；轉錄完的逐字稿另存成文字檔", {})], {}),
    ([("黃色：", {"bold": True}), ("第 4 步 retrieval_opt（V2）改動的環節", {})], {"color": MUTED}),
], size=11, gap=2)
notes(s, """這是上傳音檔的流程。前端是 Streamlit，使用者上傳音檔後，FastAPI 收到檔案，把轉錄工作丟進 Redis 佇列，馬上回應，不讓使用者等。
Celery worker 在背景用 GPU 跑 faster-whisper 的 large-v3-turbo，用 VAD 在停頓處切段、批次轉錄。
逐字稿切成 chunk，同時算 dense 向量和 BM25 的 sparse 向量，存進 Qdrant。黃色的切段是第 4 步改動的地方：改成句子邊界切段，並在每個 chunk 開頭加集名。""")
made["arch_ingest"] = s

# A2 architecture: question answering (replaces the user's slide 5 picture)
s = new_slide("系統架構：提問與回答")
row1 = [("使用者", "輸入問題"), ("Streamlit", "前端"), ("FastAPI", "POST /ask"),
        ("混合檢索", "dense + BM25\nRRF 融合"), ("前 5 個 chunk", "當作 context")]
for i, (h, b) in enumerate(row1):
    x = 0.8 + i * 1.72
    node(s, x, 1.4, 1.5, 0.9, h, b, fill=YELLOW_SOFT if i == 3 else WHITE)
    if i < 4:
        arrow(s, x + 1.52, 1.85, x + 1.7, 1.85)
row2 = [("回傳前端", "answer + sources\n（檔名、chunk 編號）"),
        ("回答", "只根據 context\n找不到就拒答"),
        ("qwen3:8b", "Ollama :11434\nnum_ctx 8192")]
for i, (h, b) in enumerate(row2):
    x = 3.38 + i * 2.0
    node(s, x, 2.75, 1.8, 1.05, h, b)
    if i > 0:
        arrow(s, x - 0.02, 3.27, x - 0.18, 3.27)
arrow(s, 8.28, 2.32, 8.28, 2.73)
box(s, 0.8, 2.75, 2.35, 1.05, fill=YELLOW_SOFT, line=None)
text(s, 0.9, 2.8, 2.2, 1.0, [("retrieval_opt（V2）", {"bold": True, "size": 11, "color": DARK}),
                             ("先取 20 個候選 → bge-reranker-base（CPU）重排留 5 個 → 每個命中連前後各 1 段一起帶出", {"size": 10})],
     gap=2)
box(s, 0.8, 4.1, 8.4, 0.75, fill=WHITE)
text(s, 0.95, 4.16, 8.1, 0.65, [
    ([("全部在本機：", {"bold": True}), ("ASR、embedding、reranker、LLM 都不呼叫外部 API；只有評估時的 judge 用 Groq", {})], {}),
    ([("黃色：", {"bold": True}), ("第 4 步 retrieval_opt（V2）改動的環節", {})], {"color": MUTED}),
], size=11, gap=2)
notes(s, """這是提問的流程。問題進來後在 Qdrant 做混合檢索：dense 向量加 BM25，用 RRF 融合，取前 5 個 chunk 當 context。
再交給 Ollama 上的 qwen3:8b 回答，規定只能根據 context，找不到就回答「cannot be found」，最後連同來源一起回傳給前端。
左下黃色是第 4 步選出的 V2：先取 20 個候選，用 CPU 上的 reranker 重排留 5 個，再把每個命中的前後各一段一起帶出。""")
made["arch_query"] = s

# D1 evaluation dataset (rebuilds the user's slide 7)
s = new_slide("評估資料集：Acquired podcast")
text(s, 0.8, 1.32, 4.6, 2.4, [
    ([("Kaggle：", {"bold": True}), ("Acquired Podcast Transcripts and RAG Evaluation", {})], {"bullet": True}),
    ("200 集逐字稿，共約 350 萬字（英文）", {"bullet": True}),
    ("QA-evaluation.csv：80 題，來自其中 27 集", {"bullet": True}),
    ("27 集音檔從 RSS 下載：75.5 小時、4.1 GB", {"bullet": True}),
    ("排除 10 題，計分 70 題", {"bullet": True}),
], size=13, gap=6)
table(s, 0.8, 3.65, 4.4, [
    ["排除原因", "題數"],
    ["答案不唯一", "4"],
    ["答案不在逐字稿裡", "3"],
    ["題意模糊", "3"],
], col_w=[3.2, 1.2], row_h=0.3, size=11)
stat(s, 5.6, 1.35, 1.1, "27", "集", vsize=30)
stat(s, 6.8, 1.35, 1.1, "80", "題", vsize=30)
stat(s, 8.0, 1.35, 1.2, "70", "題計分", color=GREEN, vsize=30)
text(s, 5.6, 2.65, 3.6, 0.3, [("例：各集的題數與長度", {"bold": True, "size": 12, "color": DARK})])
table(s, 5.6, 3.0, 3.6, [
    ["集數", "題數", "秒數"],
    ["Qualcomm", "6", "8874 s"],
    ["SpaceX", "5", "9912 s"],
    ["Enron", "5", "12786 s"],
    ["Bitcoin", "4", "11637 s"],
], col_w=[1.6, 0.8, 1.2], row_h=0.3, size=11)
notes(s, """評估資料集是 Kaggle 上的 Acquired podcast：200 集逐字稿，其中 27 集有 80 題問答。我從 RSS 下載這 27 集的音檔，一共 75.5 小時。
80 題裡排除 10 題：答案不唯一、答案不在逐字稿裡、或題意模糊，最後計分 70 題。右邊是幾集的例子，每集大約 2 到 3.5 小時。""")
made["dataset"] = s

# D2 ASR model shortlist (rebuilds the user's slide 8)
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
notes(s, """ASR 模型先從 Hugging Face 的 Open ASR Leaderboard 初選，看長文本的 WER。條件是支援英語、8GB 顯卡跑得動、WER 低，而且穩定。
留下三個候選：TheStageAI 優化過的 whisper turbo、NVIDIA 的 parakeet，以及原版的 whisper-large-v3-turbo。排行榜上 TheStageAI 的 WER 最低，但要在我們的音檔上實測才算數。""")
made["asr1"] = s

# D3 ASR field test (rebuilds the user's slide 9)
s = new_slide("ASR 選型 2：實測")
text(s, 0.8, 1.3, 8.4, 1.0, [
    ("用 Qualcomm 前 20 分鐘音檔實測，以 Kaggle 逐字稿當標準答案", {"bullet": True}),
    ("長文本不代表切段要長：模型怎麼消化長音檔，由各家自己的策略決定", {"bullet": True}),
    ("切段策略：效仿 large-v3-turbo，用 VAD 在停頓處切、每段最多 30 秒", {"bullet": True}),
], size=12, gap=3)
table(s, 0.8, 2.35, 5.6, [
    ["ASR 模型", "WER", "RTFx", "專有名詞", "峰值 VRAM"],
    ["TheStageAI/thewhisper-large-v3-turbo", "13.94%", "34.1", "104/111 (93.7%)", "6676 MiB"],
    ["nvidia/parakeet-tdt-0.6b-v3", ("14.95%", TEXT), ("292.7", RED), "103/111 (92.8%)", "7746 MiB"],
    ["openai/whisper-large-v3-turbo", ("11.78%", RED), "92.3", ("105/111 (94.6%)", RED), ("5335 MiB", RED)],
], col_w=[2.25, 0.7, 0.6, 1.2, 0.85], row_h=0.42, size=10, head_size=10, highlight={3})
box(s, 6.6, 2.35, 2.6, 1.75, fill=WHITE)
text(s, 6.7, 2.42, 2.45, 2.0, [
    ([("WER", {"bold": True}), (" =（替換 + 刪除 + 插入）÷ 總字數", {})], {}),
    ([("RTFx", {"bold": True}), (" = 音檔秒數 ÷ 處理秒數", {})], {}),
    ([("專有名詞：", {"bold": True}), ("逐字稿中的人名、地名、公司名、產品名。常用它們來提問，轉錄錯了，檢索就找不到（挑首字母大寫、不在句首的詞）", {})], {}),
], size=10, gap=5)
box(s, 0.8, 4.4, 5.6, 0.45, fill=YELLOW_SOFT, line=None)
text(s, 0.9, 4.45, 5.4, 0.35, [([("選擇：", {"bold": True}), ("openai/whisper-large-v3-turbo（產品用 faster-whisper 版本）", {})], {})],
     size=12, anchor=MSO_ANCHOR.MIDDLE)
notes(s, """再用 Qualcomm 的前 20 分鐘實測，用 Kaggle 的逐字稿當標準答案。切段策略統一用 VAD 在停頓處切，每段最多 30 秒。
結果原版的 whisper-large-v3-turbo WER 最低、專有名詞最準、顯存也最省，所以選它；parakeet 最快，但 WER 和顯存都比較差。產品裡用的是 faster-whisper 的版本。""")
made["asr2"] = s

# P1 project overview
s = new_slide("專案總覽：地端語音 RAG，評估驅動的優化")
text(s, 0.8, 1.32, 8.4, 0.5, [("把 podcast 音檔轉成可問答的知識庫，全部跑在本機（RTX 5060 8GB）；"
                                "每一個優化都先定好規則、再用評估數據決定要不要採用。", {"size": 13})])
cols = [("1", "系統", ["FastAPI + Streamlit", "Celery + Redis 背景轉錄", "Whisper turbo ASR", "Qdrant 混合檢索",
                       "qwen3:8b on Ollama"]),
        ("2", "評估", ["Acquired podcast 27 集、70 題", "ASR：WER、專有名詞召回", "RAG：RAGAS 四個指標",
                       "成對 bootstrap + 交叉驗證"]),
        ("3", "優化", ["baseline：產品原本的管線", "data_opt：ASR 前／後處理", "retrieval_opt：切段、注入、重排",
                       "generation_opt：之後的工作"])]
for i, (n, head, items) in enumerate(cols):
    card(s, 0.8 + i * 2.9, 2.05, 2.7, 2.85, head, [(t, {"bullet": True}) for t in items], num=n, size=13)
notes(s, """這個專案是一個完全跑在本機的語音 RAG 系統：使用者上傳 podcast 音檔，系統轉錄、建索引，之後就能用自然語言提問。
重點不只是把系統做出來，而是用評估來驅動優化：每一階段先在 spec 裡寫死採用規則，再跑實驗，讓數據決定要不要採用。
三個面向：左邊是系統本身，中間是評估方法，右邊是優化的階段。今天會講到 retrieval_opt 為止。""")
made["overview"] = s

# P2 development method
s = new_slide("開發方法：SDD + TDD")
steps = [("Spec", "需求、指標、採用規則\n實驗前寫死"), ("Plan", "拆成可測的 Task\n每個 Task 有介面"),
         ("TDD", "先寫失敗的測試\nRED → GREEN"), ("Review", "全分支獨立審查\n修 Critical／Important"),
         ("Decisions", "代做的決定寫進文件\n逐條給我審")]
for i, (h, b) in enumerate(steps):
    x = 0.8 + i * 1.72
    box(s, x, 1.45, 1.5, 1.45, fill=WHITE)
    badge(s, x + 0.57, 1.25, str(i + 1))
    text(s, x + 0.05, 1.7, 1.4, 0.35, [(h, {"bold": True, "size": 14, "color": DARK})], align=PP_ALIGN.CENTER)
    text(s, x + 0.05, 2.08, 1.4, 0.8, [(b, {"size": 11})], align=PP_ALIGN.CENTER)
    if i < len(steps) - 1:
        arrow(s, x + 1.52, 2.17, x + 1.7, 2.17)
stat(s, 0.8, 3.3, 2.0, "294", "自動化測試，全部在 Docker 內跑")
stat(s, 2.95, 3.3, 2.0, "事前", "採用規則在看結果前寫進 spec")
stat(s, 5.1, 3.3, 2.0, "可追溯", "每個實驗結果都 commit 進 git")
stat(s, 7.25, 3.3, 2.0, "可重現", "LLM temperature 0、固定 seed")
notes(s, """開發流程是 Spec-Driven 加 Test-Driven。
先寫 spec，把要量的指標和採用規則寫死；再拆成 plan，每個 task 先寫會失敗的測試，再寫實作讓它通過。
整個分支做完後，由獨立的 reviewer 做一次全面審查。執行中我代做的決定，會寫進 decisions 文件讓我逐條審。
目前有 294 個測試，全部在 Docker 裡跑；所有實驗結果都 commit 進 git，可以追溯。""")
made["method"] = s

# P3 evaluation roadmap (replaces slide 6)
s = new_slide("評估流程：一次只改一層")
stages = [("baseline", "產品原本的管線", "turbo ASR → 1000 字元切段 →\n混合檢索前 5 名 → qwen3:8b", DARK, WHITE),
          ("data_opt", "逐字稿優化", "轉錄提示、LLM 校正、\n刪廣告", DARK, WHITE),
          ("retrieval_opt", "檢索優化", "句子切段、集名注入、\n摘要、reranker、前後段", DARK, WHITE),
          ("generation_opt", "生成優化（之後）", "prompt、cache、\n推論加速", MUTED, WHITE)]
for i, (name, sub, body, c, f) in enumerate(stages):
    x = 0.8 + i * 2.17
    box(s, x, 1.5, 1.95, 2.2, fill=YELLOW_SOFT if i == 2 else WHITE)
    text(s, x + 0.1, 1.62, 1.75, 0.35, [(name, {"bold": True, "size": 15, "color": c})], align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 1.98, 1.75, 0.3, [(sub, {"size": 12, "color": MUTED})], align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 2.45, 1.75, 1.1, [(body, {"size": 11})], align=PP_ALIGN.CENTER)
    if i < 3:
        arrow(s, x + 1.97, 2.6, x + 2.15, 2.6)
text(s, 0.8, 3.95, 8.4, 1.1, [
    ("每一階段的起點是上一階段選出的版本；只有通過事先寫死的採用規則才換。", {"bullet": True}),
    ("今天的範圍：baseline → data_opt → retrieval_opt。generation_opt 是下一步。", {"bullet": True}),
], size=13)
notes(s, """評估分四層，每一層只改一個環節，起點是上一層選出來的版本，這樣才知道進步是哪個改動帶來的。
baseline 是產品原本的管線；data_opt 改逐字稿；retrieval_opt 改切段和檢索；generation_opt 改生成，是之後的工作。
今天講到 retrieval_opt，也就是黃色那一格。""")
made["roadmap"] = s

# P4 metrics (replaces slide 10)
s = new_slide("評估指標")
box(s, 0.8, 1.4, 4.1, 3.3)
text(s, 0.95, 1.5, 3.8, 0.4, [("ASR 指標：對照 27 集參考逐字稿", {"bold": True, "size": 14, "color": DARK})])
text(s, 0.95, 1.95, 3.8, 3.0, [
    ([("WER", {"bold": True}), ("：字詞錯誤率，扣掉凍結的廣告區段", {})], {"bullet": True}),
    ([("專有名詞召回", {"bold": True}), ("：參考稿中大寫、不在句首的詞，ASR 稿有沒有拼對（11,276 個詞、40,604 次）", {})], {"bullet": True}),
    ([("答案關鍵詞召回", {"bold": True}), ("：80 題標準答案的 156 個關鍵詞，只當護欄", {})], {"bullet": True}),
], size=13, gap=8)
box(s, 5.1, 1.4, 4.1, 3.3)
text(s, 5.25, 1.5, 3.8, 0.4, [("RAG 指標：RAGAS", {"bold": True, "size": 14, "color": DARK})])
text(s, 5.25, 1.95, 3.8, 3.0, [
    ([("Context Recall", {"bold": True}), ("：標準答案的陳述，有幾成在前 5 個 chunk 找得到", {})], {"bullet": True}),
    ([("Context Precision", {"bold": True}), ("：有用的 chunk 是否排在前面", {})], {"bullet": True}),
    ([("Faithfulness", {"bold": True}), ("：回答有沒有依據 chunk（只報告）", {})], {"bullet": True}),
    ([("Answer Correctness", {"bold": True}), ("：0.75 × 事實 F1 + 0.25 × 語意相似度", {})], {"bullet": True}),
], size=13, gap=8)
footnote(s, "Judge：Groq 上的 gpt-oss-120b，temperature 0；每個版本評一次約 110 萬 tokens、4–5 分鐘")
notes(s, """指標分兩組。左邊是 ASR 指標，直接拿逐字稿和參考稿比：WER、專有名詞召回、答案關鍵詞召回。專有名詞特別重要，因為使用者常用人名、公司名來提問。
右邊是 RAG 指標，用 RAGAS 計算，judge 是 Groq 上的 gpt-oss-120b，temperature 0。
Context Recall 和 Precision 看檢索，Faithfulness 和 Answer Correctness 看生成。Answer Correctness 是事實 F1 和語意相似度的加權。""")
made["metrics"] = s

# P5 statistics
s = new_slide("怎麼判斷是真的進步：成對 bootstrap")
text(s, 0.8, 1.35, 4.2, 3.0, [
    ("每一題算「新版 − 舊版」的差，同一題兩版比，題目難易互相抵銷", {"bullet": True}),
    ("從 70 個差值有放回地抽 70 個、算平均，重複 1 萬次", {"bullet": True}),
    ("取中間 95% 當信賴區間：整段 < 0 才算顯著變差", {"bullet": True}),
    ("以「集數」為單位重抽：同一集的題目會一起變動，區間比較誠實", {"bullet": True}),
], size=13, gap=8)
box(s, 5.25, 1.4, 3.95, 3.3)
text(s, 5.4, 1.5, 3.7, 0.35, [("例：prompt_llm 的 Context Recall", {"bold": True, "size": 13, "color": DARK})])
ax_y, x0, x1, lo_v, hi_v = 3.2, 5.55, 8.9, -0.20, 0.10
X = lambda v: x0 + (v - lo_v) / (hi_v - lo_v) * (x1 - x0)
ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x0), Inches(ax_y), Inches(x1), Inches(ax_y))
ln.line.color.rgb = MUTED
ci = box(s, X(-0.1429), ax_y - 0.12, X(0.0357) - X(-0.1429), 0.24, fill=YELLOW, line=None, shape=MSO_SHAPE.RECTANGLE)
z = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(X(0)), Inches(ax_y - 0.35), Inches(X(0)), Inches(ax_y + 0.35))
z.line.color.rgb = DARK
z.line.width = Pt(1.5)
box(s, X(-0.05) - 0.08, ax_y - 0.08, 0.16, 0.16, fill=DARK, line=None, shape=MSO_SHAPE.OVAL)
text(s, X(-0.05) - 0.6, ax_y - 0.62, 1.2, 0.3, [("平均 −0.050", {"size": 11, "bold": True})], align=PP_ALIGN.CENTER)
text(s, X(0) - 0.3, ax_y + 0.38, 0.6, 0.3, [("0", {"size": 11, "bold": True})], align=PP_ALIGN.CENTER)
text(s, X(-0.1429) - 0.5, ax_y + 0.2, 1.0, 0.3, [("−0.143", {"size": 10, "color": MUTED})], align=PP_ALIGN.CENTER)
text(s, X(0.0357) - 0.5, ax_y + 0.2, 1.0, 0.3, [("+0.036", {"size": 10, "color": MUTED})], align=PP_ALIGN.CENTER)
text(s, 5.4, 3.95, 3.7, 0.7, [("區間跨過 0 → 和 baseline 分不出差別。\n70 題太少：只抓得到約 ±0.09 以上的差距。", {"size": 11})])
notes(s, """平均分數高一點不代表真的進步，所以每個比較都用成對 bootstrap。
做法是：每一題算新版減舊版，從這 70 個差值重抽 1 萬次，取中間 95% 當信賴區間。整段在 0 以下才算顯著變差。
右邊是實際的例子：prompt_llm 的 Context Recall 平均低 0.05，但區間從 −0.14 到 +0.04，跨過 0，所以分不出差別。
因為同一集的題目常常一起變動，交叉驗證的報告另外用「以集數為單位」重抽，區間比較寬也比較誠實。""")
made["stats"] = s

# P6 baseline results (replaces slide 11)
s = new_slide("Baseline：產品原本的管線")
text(s, 0.8, 1.3, 8.4, 0.4, [("ASR 稿直接建索引：1000 字元切段、混合檢索（bge-small + BM25，RRF）前 5 名、qwen3:8b 回答",
                               {"size": 12, "color": MUTED})])
text(s, 0.8, 1.75, 4.0, 0.35, [("ASR（27 集合計）", {"bold": True, "size": 14, "color": DARK})])
stat(s, 0.8, 2.15, 1.3, "15.43%", "WER", vsize=24)
stat(s, 2.15, 2.15, 1.3, "93.1%", "專有名詞（次數）", vsize=24)
stat(s, 3.5, 2.15, 1.3, "130/131", "答案關鍵詞", vsize=24)
text(s, 5.2, 1.75, 4.0, 0.35, [("RAG（70 題）", {"bold": True, "size": 14, "color": DARK})])
for i, (v, l) in enumerate([("0.817", "Context Recall"), ("0.646", "Context Precision"),
                             ("0.812", "Faithfulness"), ("0.590", "Answer Correctness")]):
    stat(s, 5.2 + (i % 2) * 2.0, 2.15 + (i // 2) * 1.05, 1.9, v, l, vsize=24)
box(s, 0.8, 3.45, 4.0, 1.5, fill=YELLOW_SOFT, line=None)
text(s, 0.95, 3.55, 3.7, 1.35, [
    ([("7 題拒答", {"bold": True}), ("：qwen 回「The answer cannot be found in the documents.」", {})], {}),
    ("多數是檢索沒找到答案；少數是答案在 chunk 裡，但 qwen 太保守", {"size": 11, "color": MUTED}),
], size=12)
notes(s, """這是 baseline，也就是產品原本的管線，直接把 ASR 逐字稿切成 1000 字元的 chunk 建索引。
ASR 的 WER 是 15.43%，專有名詞的出現次數有 93% 拼對；156 個答案關鍵詞裡，參考稿找得到 131 個，ASR 稿找得到 130 個，ASR 幾乎沒有弄丟答案。
RAG 方面 Context Recall 0.817，Answer Correctness 0.59；70 題裡有 7 題 qwen 拒答，後面會分析原因。""")
made["baseline"] = s

# P7 data_opt experiments
s = new_slide("data_opt：四個逐字稿實驗")
exps = [("1", "prompt", "轉錄時用 initial_prompt 提示集名和詞表前 60 個名字", "整集重新轉錄，標點斷句處處不同；產品要有集名"),
        ("2", "llm", "qwen3:8b 參考詞表逐段校正拼字，字數變動 > 5% 就退回原文", "改對和改錯互相抵銷，例如 LVMH→LVM"),
        ("3", "prompt_llm", "1 + 2 組合：在 prompt 的逐字稿上再做 LLM 校正", "繼承兩者的問題"),
        ("4", "adcut", "贊助口播用規則切（99 段），其餘宣傳交給 qwen 逐句判斷", "qwen 誤刪約 30–40 句正文")]
for i, (n, name, how, issue) in enumerate(exps):
    x, y = 0.8 + (i % 2) * 4.3, 1.35 + (i // 2) * 1.85
    box(s, x, y, 4.1, 1.7)
    badge(s, x + 0.15, y + 0.15, n)
    text(s, x + 0.6, y + 0.12, 3.4, 0.42, [(name, {"bold": True, "size": 15, "color": DARK})], anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.15, y + 0.62, 3.8, 1.05, [(how, {"size": 12}), ([("已知問題：", {"bold": True}), (issue, {})], {"size": 11, "color": MUTED})])
footnote(s, "防止偷看答案：詞表只取自 metadata 和 27 集以外的 173 集逐字稿")
notes(s, """data_opt 做了四個實驗。第一個 prompt：轉錄時把集名和常見人名提示給 Whisper。第二個 llm：轉錄後讓 qwen 參考詞表校正拼字，字數變太多就退回原文。
第三個是前兩個的組合。第四個 adcut 是刪廣告：贊助口播用規則切，其他宣傳交給 qwen 判斷。
詞表只來自 metadata 和評估以外的 173 集，避免偷看答案。""")
made["data_exps"] = s

# P8 rule 1
s = new_slide("規則 1：ASR 指標")
table(s, 0.8, 1.35, 8.4, [
    ["變體", "WER", "專有名詞（不重複）", "專有名詞（次數）", "占全部次數", "答案關鍵詞", "規則 1"],
    ["prompt", "15.42%", "+25", "+130", "+0.32%", "±0", ("通過", GREEN)],
    ["llm", "15.43%", "+24", "+102", "+0.25%", "+1", ("通過", GREEN)],
    ["prompt_llm", "15.44%", "+38", "+189", "+0.47%", "±0", ("通過", GREEN)],
    ["adcut", "15.60%", "−150", "−478", "−1.18%", "±0", ("未通過", RED)],
], col_w=[1.4, 1.0, 1.4, 1.3, 1.1, 1.1, 1.1], row_h=0.36, size=12)
text(s, 0.8, 3.35, 8.4, 1.6, [
    ("規則：WER 降 ≥ 0.3 點，或專有名詞多對 ≥ 2 個；而且不能變差", {"bullet": True, "color": MUTED}),
    ("ASR 的改善都很小：最多的 prompt_llm 也只改對 0.47% 的專有名詞，答案關鍵詞幾乎沒變", {"bullet": True}),
    ("adcut 沒過是預期中的：參考稿裡也有同樣的口播，刪掉就被算成少對", {"bullet": True}),
], size=13, gap=6)
notes(s, """規則 1 看 ASR 指標，要專有名詞多對兩個以上，而且其他指標不能變差。
前三個都通過，但改善很小：最多的 prompt_llm 也只多拼對 189 次，占全部專有名詞出現次數的 0.47%，答案關鍵詞幾乎沒變。
adcut 沒通過是預期中的，因為參考稿本身也含有同樣的廣告口播，刪掉就被當成少對。照使用者決定，它還是繼續跑規則 2，看檢索有沒有幫助。""")
made["rule1"] = s

# P9 rule 2
s = new_slide("規則 2：RAG 護欄")
text(s, 0.8, 1.22, 8.4, 0.3, [("和 baseline 的成對比較：平均差，下面是 95% 信賴區間", {"size": 11, "color": MUTED})])
table(s, 0.8, 1.55, 8.4, [
    ["變體", "Context Recall", "Context Precision", "Answer Correctness", "拒答", "護欄"],
    ["prompt", "−0.011\n[−0.089, +0.068]", "−0.018\n[−0.091, +0.056]", "+0.021\n[−0.051, +0.092]", "6", ("通過", GREEN)],
    ["llm", "−0.007\n[−0.021, +0.000]", "−0.005\n[−0.064, +0.054]", "−0.027\n[−0.072, +0.011]", "7", ("通過", GREEN)],
    ["prompt_llm", "−0.050\n[−0.143, +0.036]", "−0.054\n[−0.134, +0.028]", "−0.016\n[−0.103, +0.070]", "4", ("通過", GREEN)],
    ["adcut", "−0.033\n[−0.107, +0.038]", "+0.008\n[−0.068, +0.085]", "−0.026\n[−0.085, +0.031]", "9", ("通過", GREEN)],
], col_w=[1.4, 1.75, 1.75, 1.75, 0.75, 1.0], row_h=0.5, size=12)
text(s, 0.8, 4.15, 8.4, 0.9, [
    ("規則：CR 和 AC 都不能顯著變差。四個都通過，但沒有一個在檢索上顯著變好", {"bullet": True}),
    ("baseline 拒答 7 題：prompt_llm 最少（4），adcut 最多（9）", {"bullet": True}),
], size=13, gap=6)
notes(s, """規則 2 是 RAG 護欄：Context Recall 和 Answer Correctness 都不能比 baseline 顯著變差。
表格裡是和 baseline 的平均差，下面是 95% 信賴區間。四個變體的區間都跨過 0，所以都通過護欄；但也沒有一個在檢索上顯著變好，CR 的平均反而都略降。
最後一欄是拒答題數，prompt_llm 最少，adcut 最多。""")
made["rule2"] = s

# P10 refusals (replaces slide 13)
s = new_slide("為什麼 qwen 拒答")
card(s, 0.8, 1.35, 4.1, 2.0, "檢索沒找到答案（多數）", [
    ("q28、q80 每個版本都沒檢索到答案，CR = 0", {"bullet": True}),
    ("逐字稿一點小改動，答案 chunk 就可能擠進或掉出前 5 名：prompt 救回 q06、q40，卻弄丟 q43", {"bullet": True}),
], num="1", size=13)
card(s, 5.1, 1.35, 4.1, 2.0, "答案在 chunk 裡，qwen 太保守", [
    ("q49：chunk 寫「40% of the voting power」，題目問「持股」→ 拒答", {"bullet": True}),
    ("q43：chunk 有「the crazy 5% rent charge」，沒連到「租金占營收比」", {"bullet": True}),
], num="2", size=13)
box(s, 0.8, 3.6, 8.4, 0.85, fill=YELLOW_SOFT, line=None)
text(s, 0.95, 3.7, 8.1, 1.0, [
    ([("不跳過拒答題：", {"bold": True}), ("拒答是系統的結果，不是題目的問題；用 baseline 的表現刪題，會刪掉變體能改進的地方。", {})], {}),
    ([("評分修正：", {"bold": True}), ("RAGAS 在回答拆不出陳述時，把事實分數當滿分；改成 0（事前寫進 spec 的事後修訂）。", {})], {}),
], size=12)
notes(s, """拒答的原因分兩類。多數是檢索沒找到答案，例如 q28、q80 在每個版本都沒檢索到，qwen 照規定拒答。而且逐字稿一點小改動，答案 chunk 就可能擠進或掉出前 5 名。
第二類是答案其實在 chunk 裡，但 qwen 在「只能根據 context」的規則下太保守，例如 q49 把持股和投票權當成不同的東西。
另外兩件事：拒答題不能跳過，否則會刪掉變體能改進的地方；還有我發現 RAGAS 會把拆不出陳述的拒答當成滿分，已經修正為 0 分。""")
made["refusal"] = s

# P11 chunk reshuffling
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
text(s, 7.45, 1.85, 1.8, 1.2, [("前面 125 處小改動（多數只是標點）→ 答案句後移約 170 字元 → 被切成兩半，CR 1 → 0", {"size": 11})])
text(s, 0.8, 3.45, 8.4, 0.35, [("不用答案關鍵詞、逐題比對支持答案的 chunk 文字：", {"bold": True, "size": 13, "color": DARK})])
stat(s, 0.8, 3.85, 2.0, "34", "題 CR 有變化", vsize=26)
stat(s, 2.9, 3.85, 2.0, "4", "題是真效果", color=RED, vsize=26)
stat(s, 5.0, 3.85, 2.0, "≈ 0.5%", "ASR 改到的專有名詞", vsize=26)
text(s, 7.1, 3.9, 2.1, 1.1, [("1000 字元切段對任何改動都很敏感，雜訊蓋過 ASR 的效果", {"size": 11, "bold": True})])
notes(s, """這是整個 data_opt 最重要的發現。q08 這題，答案那一句在四份逐字稿裡一字不差，但 prompt_llm 前面有 125 處小改動，多數只是標點，讓答案句往後移了 170 個字元。
chunk 是每 1000 字元切一刀，所以切點跟著移動，答案被切成兩半：一半有 Boussac，一半有 15 million，兩個都沒排進前 5 名。
我逐題比對了 34 題 CR 有變化的題目，只有 4 題是 ASR 處理真的改到了內容，其他全是切點洗牌。也就是說，雜訊遠大於 ASR 的效果。這也是 retrieval_opt 要先處理切段的原因。""")
made["reshuffle"] = s

# P12 cross-validation design
s = new_slide("沒有保留測試題 → 依集數 3-fold 交叉驗證")
text(s, 0.8, 1.3, 4.0, 1.9, [
    ("原本所有決定都用同一組 70 題，最後的數字會偏樂觀", {"bullet": True}),
    ("70 題太少，固定切一次兩邊都不夠用", {"bullet": True}),
    ("27 集分 3 組、每組 9 集；依題數平衡為 24 / 23 / 23", {"bullet": True}),
    ("看任何第 4 步結果之前凍結（seed 固定）", {"bullet": True}),
], size=12, gap=6)
for r in range(3):
    y = 1.4 + r * 0.55
    text(s, 5.0, y, 0.9, 0.4, [(f"第 {r + 1} 輪", {"size": 11, "bold": True, "color": DARK})], anchor=MSO_ANCHOR.MIDDLE)
    for c in range(3):
        test = c == r
        b = box(s, 5.9 + c * 1.1, y, 1.0, 0.4, fill=YELLOW if test else WHITE)
        p = b.text_frame.paragraphs[0]
        b.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
        p.alignment = PP_ALIGN.CENTER
        _run(p, "測試" if test else "開發", 11, test, TEXT)
text(s, 5.0, 3.1, 4.2, 0.3, [("開發集照規則選版本，再到沒看過的集數上測", {"size": 11, "color": MUTED})])
box(s, 0.8, 3.55, 8.4, 1.2, fill=YELLOW_SOFT, line=None)
text(s, 0.95, 3.63, 8.1, 1.1, [
    ([("怎麼讀：", {"bold": True}), ("三輪的測試題合起來剛好 70 題、每題一次 → 算平均差和 95% 信賴區間（以集數重抽）。", {})], {}),
    ([("不要拿「3 組平均 ± 標準差」判斷顯著：", {"bold": True}), ("只有 3 個數字，而且三輪的開發集互相重疊。它只描述穩定度。", {})], {}),
    ([("上產品的版本", {"bold": True}), ("用全部 70 題照同樣規則選；效果以交叉驗證的估計為準。", {})], {}),
], size=12)
notes(s, """做到一半我發現一個問題：所有的決定都用同一組 70 題，沒有保留測試題，最後報告的數字會偏樂觀。
70 題又太少，固定切一次的話開發和測試都不夠，所以改成依集數的 3-fold 交叉驗證：27 集分 3 組，每組 9 集，題數平衡成 24、23、23。
每一輪用兩組當開發集、照規則選版本，再到第三組沒看過的集數上測。三輪的測試題合起來剛好 70 題，用它算信賴區間。
分組在看任何第 4 步結果之前就凍結了。""")
made["cv"] = s

# P13 data_opt under CV
s = new_slide("data_opt 的交叉驗證")
text(s, 0.8, 1.25, 5.0, 0.3, [("和 baseline 的差（3 組平均）", {"bold": True, "size": 12, "color": DARK})])
hbars(s, 0.8, 1.6, 5.1, ["prompt", "llm", "prompt_llm", "adcut"],
      [("Context Recall", DARK, [-0.012, -0.007, -0.050, -0.035]),
       ("Context Precision", MUTED, [-0.018, -0.006, -0.054, 0.008]),
       ("Answer Correctness", YELLOW, [0.021, -0.027, -0.016, -0.026])], lo=-0.08, hi=0.04)
text(s, 6.05, 1.35, 3.2, 3.7, [
    ([("baseline 自己的 CR", {"bold": True}), ("在三組之間從 0.715 跳到 0.913；變體的差距只有 ±0.05", {})], {"bullet": True}),
    ("多數差值在三組之間正負不一 → 和雜訊一致", {"bullet": True}),
    ([("只有 prompt_llm", {"bold": True}), (" 的 CR、CP 三組都是負的（純靠運氣三組同號的機率約 25%）", {})], {"bullet": True}),
    ([("決定：data_opt = baseline", {"bold": True, "color": DARK}), ("。沒有變體顯示穩定的好處，baseline 也最簡單：不需要集名，也不必多跑 qwen", {})], {"bullet": True}),
], size=12, gap=8)
notes(s, """把 data_opt 的四個變體放到 3 組上各算一次，左邊是三組平均的差。
最重要的觀察是：baseline 自己在三組之間，CR 就從 0.715 跳到 0.913，組和組的差距遠大於變體之間的差距。
多數變體的差值在三組之間正負不一，符合雜訊；只有 prompt_llm 在三組都略差。
所以 data_opt 選 baseline：沒有變體有穩定的好處，而 baseline 最簡單，產品不需要集名，也不用多跑一次 qwen。""")
made["data_cv"] = s

# P14 retrieval problem analysis
s = new_slide("retrieval_opt：先找出檢索的問題")
stat(s, 0.8, 1.4, 2.0, "22 / 350", "前 5 名的 chunk 剛好結束在句尾", vsize=26)
stat(s, 3.0, 1.4, 2.0, "32 / 70", "題的 5 個 chunk 全來自正確那一集", vsize=26)
stat(s, 5.2, 1.4, 2.0, "8 / 15", "CR 未滿分的題：集對了、段錯了", vsize=26)
stat(s, 7.4, 1.4, 1.8, "~5", "題真的被別集擠掉", vsize=26)
card(s, 0.8, 2.75, 4.1, 1.95, "問題 1：切段很粗糙", [
    ("ASR 稿每集一整行、沒有換行，chunk 幾乎都在句子中間被切斷", {"bullet": True}),
    ("chunk 之間只重疊 20 字元；切點對小改動很敏感", {"bullet": True}),
], num="1", size=13)
card(s, 5.1, 2.75, 4.1, 1.95, "問題 2：找對集，但找錯段", [
    ("多數題的前 5 名都來自正確那一集，偏偏不是含答案的那一段", {"bullet": True}),
    ("只有 32 / 70 題寫了公司名，chunk 內文也常不提公司名", {"bullet": True}),
], num="2", size=13)
notes(s, """進入 retrieval_opt 前，我先從 baseline 的資料找問題。
第一個問題是切段很粗糙：ASR 逐字稿沒有換行，前 5 名的 350 個 chunk 只有 22 個剛好結束在句尾，重疊也只有 20 個字元，這也是剛剛切點洗牌的根源。
第二個問題是「找對集，但找錯段」：CR 沒拿滿分的 15 題裡，有 8 題的前 5 名大多來自正確的那一集，只是沒有包含答案的那一段。真正被別集擠掉的大約只有 5 題。""")
made["r_problem"] = s

# P15 strategies
s = new_slide("策略：對症，而且產品負擔得起")
table(s, 0.8, 1.32, 8.4, [
    ["#", "策略", "對應的問題", "產品成本"],
    ["①", "句子邊界切段（400 字元）", "問題 1：切在句子中間", "零"],
    ["②", "每個 chunk 開頭注入集名（取自檔名）", "chunk 不提公司名", "零"],
    ["③", "每集一段摘要，加在 chunk 開頭（輕量 Contextual Retrieval）", "補整集脈絡", "每集約 10 多次 qwen 呼叫"],
    ["④", "Cross-Encoder Reranker（CPU）：取 20 名重排留 5 名", "問題 2：找錯段", "每次提問 +1.3 秒（實測）"],
    ["⑤", "前後段視窗：命中的 chunk 連前後各 1 段一起帶出", "答案跨在兩段之間", "零"],
], col_w=[0.45, 3.85, 2.3, 1.8], row_h=0.42, size=11, left_cols=(1, 2))
text(s, 0.8, 3.95, 8.4, 1.1, [
    ([("刷掉的點子：", {"bold": True}), ("完整版 Contextual Retrieval（每個 chunk 叫一次 qwen，每集多約 9 分鐘）、"
                                     "HyDE／query 改寫（提問時間約兩倍）、Metadata Pre-filtering（38 題得先猜是哪一集，猜錯就救不回）、"
                                     "MMR 去重（可能刪掉同集的相關段落）", {})], {}),
], size=11)
notes(s, """策略的篩選條件有兩個：要對症，而且產品負擔得起，因為最後要放進產品。
① 句子邊界切段對應問題 1；② 注入集名、③ 每集摘要，讓 chunk 帶有是哪一集的資訊；④ reranker 對應找錯段的問題，我實測在 CPU 上每題多 1.3 秒；⑤ 前後段視窗處理答案跨兩段的情況。
下面是刷掉的點子，主要原因都是成本：例如完整版 Contextual Retrieval 每個 chunk 都要叫一次 qwen，上傳一集要多等 9 分鐘。""")
made["r_strategy"] = s

# P16 variants & rule
s = new_slide("變體與採用規則")
vs = [("V1", "① + ② + ⑤", "和 data_opt 比"), ("V2", "V1 + ④ reranker", "和 V1 比"),
      ("V3", "V1 + ③ 摘要", "和 V1 比"), ("V4", "① ～ ⑤ 全部", "V3 贏過 V1 才算數")]
for i, (n, comp_, vs_) in enumerate(vs):
    x = 0.8 + i * 2.15
    box(s, x, 1.4, 1.95, 1.55)
    badge(s, x + 0.75, 1.5, n, d=0.45, size=13)
    text(s, x + 0.1, 2.02, 1.75, 0.4, [(comp_, {"bold": True, "size": 13, "color": DARK})], align=PP_ALIGN.CENTER)
    text(s, x + 0.1, 2.45, 1.75, 0.4, [(vs_, {"size": 11, "color": MUTED})], align=PP_ALIGN.CENTER)
box(s, 0.8, 3.2, 8.4, 1.5, fill=YELLOW_SOFT, line=None)
text(s, 0.95, 3.28, 8.1, 1.4, [
    ("採用規則（實驗前寫死，不要求顯著）", {"bold": True, "size": 14, "color": DARK}),
    ("CR 或 CP 的平均提升，另一個的平均下降不超過 0.025", {"bullet": True}),
    ("Answer Correctness 沒有顯著變差", {"bullet": True}),
    ("交叉驗證：每一輪在開發集上照規則選，最後用全部 70 題選上產品的版本", {"bullet": True}),
], size=13, gap=4)
notes(s, """變體這樣排：①②⑤ 幾乎零成本，一定做，組成 V1，和 data_opt 比。V2 加上 reranker、V3 加上摘要，都和 V1 比。V4 是全部，只有 V3 贏過 V1 才算數。
採用規則在實驗前就寫死：CR 或 CP 的平均要提升，另一個不能掉超過 0.025，而且 Answer Correctness 不能顯著變差。這一步不要求統計顯著，因為 70 題測不出小的進步。
選擇在交叉驗證的每一輪各做一次，上產品的版本用全部 70 題選。""")
made["r_variants"] = s


# P17 / P18 step 4 results, from the result files
def build_step4():
    FX = json.loads(Path("fixed_v.json").read_text(encoding="utf-8-sig"))
    excl = {r["qid"] for r in json.loads((REPO / "eval/acqpod/frozen/excluded.json").read_text(encoding="utf-8"))}

    def refusals(d):
        rows_ = [json.loads(l) for l in (REPO / d / "answers.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        return sum(1 for r in rows_ if r["qid"] not in excl and "cannot be found" in r["answer"].lower())

    # --- results
    s = new_slide("retrieval_opt 結果：照規則選出 V2")
    text(s, 0.8, 1.22, 8.4, 0.3, [("各版本和 baseline 比：平均差，下面是 95% 信賴區間（以集數重抽）", {"size": 11, "color": MUTED})])
    names = {"v1": "V1  ①②⑤", "v2": "V2  + reranker", "v3": "V3  + 摘要", "v4": "V4  全部"}
    rows = [["版本", "Context Recall", "Context Precision", "Answer Correctness", "拒答"],
            ["baseline", "—", "—", "—", str(refusals("eval/results/02-baseline"))]]
    for v in ("v1", "v2", "v3", "v4"):
        f = FX[v]
        cell = lambda m: f"{f[m]['mean']:+.3f}\n[{f[m]['ci_episode'][0]:+.3f}, {f[m]['ci_episode'][1]:+.3f}]"
        rows.append([names[v], cell("context_recall"), cell("context_precision"), cell("answer_correctness"),
                     str(refusals(f"{R4}/rag/{v}"))])
    table(s, 0.8, 1.55, 5.75, rows, col_w=[1.3, 1.3, 1.3, 1.3, 0.55], row_h=0.44, size=11, head_size=10, highlight={3})
    # selection path
    path = [("V1 vs baseline", "採用", "CP +0.046"), ("V2 vs V1", "採用", "CR +0.086（顯著）"),
            ("V3 vs V1", "不採用", "CR −0.031"), ("V4", "不納入", "V3 沒贏 V1")]
    text(s, 6.8, 1.5, 2.4, 0.3, [("照事先規則的選擇過程", {"bold": True, "size": 12, "color": DARK})])
    for i, (h, verdict, why) in enumerate(path):
        y = 1.88 + i * 0.68
        ok = verdict == "採用"
        b = box(s, 6.8, y, 2.4, 0.55, fill=YELLOW_SOFT if ok else WHITE)
        text(s, 6.9, y + 0.03, 2.25, 0.5, [[(h + "  ", {"bold": True, "size": 11, "color": DARK}),
                                            (verdict, {"bold": True, "size": 11, "color": GREEN if ok else RED})],
                                           (why, {"size": 10, "color": MUTED})], gap=0)
    text(s, 0.8, 4.72, 8.4, 0.4, [([("reranker 是唯一有實際效果的策略；", {"bold": True}),
                                    (f"CPU 上每題多 {LAT['mean_s']:.2f} 秒（P90 {LAT['p90_s']:.2f} 秒），低於 2 秒上限", {})], {})], size=12)
    notes(s, f"""這是第 4 步的結果。表格是每個版本固定不變、直接和 baseline 比，黃色是照規則選出的 V2。
右邊是照事先規則的選擇過程：V1 對 baseline 因為 CP 進步而採用；V2 加上 reranker，CR 對 V1 顯著進步 0.086，是所有兩兩比較裡唯一顯著的進步；V3 加摘要反而變差，所以照規則 V4 不納入。
所以 retrieval_opt 是 V2。reranker 在 CPU 上每題多 {LAT['mean_s']:.2f} 秒，在 2 秒的上限內。
另外 V3 的拒答增加到 11 題，摘要讓檢索變差；V4 拒答只有 3 題，下一頁會再談。""")
    made["r_results"] = s

    # --- cross-validation
    s = new_slide("交叉驗證：誠實的估計")
    fold_rows = [["測試組（題數）", "開發集上選出", "測試 CR", "測試 CP", "測試 AC"]]
    for i, f in enumerate(CV["folds"]):
        d = f["test_mean_diff"]
        pick = "V2" if f["choice"] == "v2" else ("baseline（V1 沒過關）" if f["choice"] == "data_opt" else f["choice"].upper())
        fold_rows.append([f"第 {i + 1} 組（{f['n_test']}）", pick, f"{d['context_recall']:+.3f}",
                          f"{d['context_precision']:+.3f}", f"{d['answer_correctness']:+.3f}"])
    p = CV["pooled"]
    ci = lambda m: p[m].get("ci_episode", p[m]["ci"])
    fold_rows.append(["合起來（70）", "",
                      f"{p['context_recall']['mean_diff']:+.3f}\n[{ci('context_recall')[0]:+.3f}, {ci('context_recall')[1]:+.3f}]",
                      f"{p['context_precision']['mean_diff']:+.3f}\n[{ci('context_precision')[0]:+.3f}, {ci('context_precision')[1]:+.3f}]",
                      f"{p['answer_correctness']['mean_diff']:+.3f}\n[{ci('answer_correctness')[0]:+.3f}, {ci('answer_correctness')[1]:+.3f}]"])
    table(s, 0.8, 1.35, 5.2, fold_rows, col_w=[1.3, 1.81, 0.7, 0.7, 0.69], row_h=0.42, size=11, head_size=10,
          highlight={4})
    v2, v4 = FX["v2"]["context_recall"]["folds"], FX["v4"]["context_precision"]
    text(s, 6.2, 1.35, 3.0, 3.3, [
        ([("選擇流程不穩：", {"bold": True}), ("第一關 V1 對 baseline 的 CR 是 −0.019，接近 −0.025 的下限，換一批題目就過不了", {})], {"bullet": True}),
        ([("V2 本身：", {"bold": True}), (f"三組的 CR 差是 {v2[0]:+.2f}、{v2[1]:+.2f}、{v2[2]:+.2f}；第 2 組 baseline 已經 0.913，空間很小", {})], {"bullet": True}),
        ([("事後觀察：", {"bold": True}), (f"V4 的 CP {v4['mean']:+.3f}，是唯一顯著、三組都正的版本，但被事先的規則排除", {})], {"bullet": True}),
    ], size=12, gap=8)
    text(s, 0.8, 4.7, 8.4, 0.4, [("交叉驗證估計的是「選擇流程」在沒看過的集數上的效果：分不出差別。要上產品，還需要更多題目確認。",
                                  {"size": 12, "bold": True, "color": DARK})])
    notes(s, f"""這是交叉驗證，誠實的估計。每一輪用兩組集數照同樣規則選版本，再到第三組測。
結果三輪裡有兩輪在開發集上連 V1 都沒過，停在 baseline；只有第 2 組當測試時選出 V2，而 V2 在第 2 組剛好變差。合起來 70 題，CR 是 {p['context_recall']['mean_diff']:+.3f}，分不出差別。
原因是選擇流程的第一關不穩：V1 單獨的 CR 是 −0.019，剛好在 −0.025 的容許下限附近。這也說明交叉驗證估計的是「流程」，不是 V2 本身：V2 固定時，另外兩組的 CR 都進步約 0.15。
事後還觀察到 V4 是唯一 CP 顯著進步、而且三組都是正的版本，但事先的規則排除了它。我不會看了結果才改規則；要上產品，需要更多題目確認。""")
    made["r_cv"] = s

    # --- all nine versions, absolute scores on the 70 questions
    s = new_slide("評分總表：九個版本（70 題）")
    runs = [("起點", "baseline", "eval/results/02-baseline", "data_opt"),
            ("第 3 步", "prompt", "eval/results/03-asr/rag/prompt", ""),
            ("第 3 步", "llm", "eval/results/03-asr/rag/llm", ""),
            ("第 3 步", "prompt_llm", "eval/results/03-asr/rag/prompt_llm", ""),
            ("第 3 步", "adcut", "eval/results/03-asr/rag/adcut", ""),
            ("第 4 步", "V1  ①②⑤", f"{R4}/rag/v1", ""),
            ("第 4 步", "V2  + reranker", f"{R4}/rag/v2", "retrieval_opt"),
            ("第 4 步", "V3  + 摘要", f"{R4}/rag/v3", ""),
            ("第 4 步", "V4  全部", f"{R4}/rag/v4", "")]
    mets = ("context_recall", "context_precision", "faithfulness", "answer_correctness")
    vals = []
    for _, _, d, _ in runs:
        m = json.loads((REPO / d / "ragas.json").read_text(encoding="utf-8"))["metrics"]
        vals.append([m[k]["mean"] for k in mets])
    best = [max(v[j] for v in vals) for j in range(4)]
    rows = [["階段", "版本", "Context Recall", "Context Precision", "Faithfulness", "Answer Correctness", "拒答", "選為"]]
    for (stage, name, d, picked), v in zip(runs, vals):
        cells = [(f"{x:.3f}", GREEN) if abs(x - best[j]) < 1e-9 else f"{x:.3f}" for j, x in enumerate(v)]
        rows.append([stage, name, *cells, str(refusals(d)), picked])
    table(s, 0.8, 1.3, 8.4, rows, col_w=[0.75, 1.3, 1.1, 1.2, 1.0, 1.25, 0.5, 1.3], row_h=0.34, size=11,
          head_size=10, highlight={1, 7}, left_cols=(0, 1))
    footnote(s, "70 題的平均；綠色為該欄最高。Faithfulness 不計 judge 失敗的題（66–68 題）。顯著與否看成對比較。")
    notes(s, """最後把九個版本的四個分數放在一起看。上面五列是第 3 步，baseline 也就是 data_opt；下面四列是第 4 步，黃色的 V2 是照規則選出的 retrieval_opt。
V2 的 Context Recall 0.883 是全部最高；V4 的 Context Precision、Faithfulness、Answer Correctness 最高，拒答也最少，只有 3 題。
第 3 步的四個變體和 baseline 差不多，大多略低，和前面切點洗牌的分析一致。要注意這是平均分數，差距是否可信要看成對比較和交叉驗證。""")
    made["r_summary"] = s


if STEP4_DONE:
    build_step4()

# P19 conclusion
s = new_slide("結論與下一步")
card(s, 0.8, 1.35, 4.1, 2.9, "學到的事", [
    ("先定規則再看數據：每一階段的採用規則都在實驗前寫死", {"bullet": True}),
    ("看平均之前先看雜訊：1000 字元切段讓分數隨小改動洗牌，掩蓋了 ASR 的效果", {"bullet": True}),
    ("reranker 是唯一有實際效果的策略；摘要反而讓檢索變差", {"bullet": True}),
    ("資料少就要誠實：交叉驗證顯示 70 題還不足以確認改善", {"bullet": True}),
], num="✓", size=13)
card(s, 5.1, 1.35, 4.1, 2.9, "下一步", [
    ("擴充評估題目，確認 V2／V4 的改善不是雜訊，再決定產品預設值", {"bullet": True}),
    ("qwen 太保守：q49、q43 答案就在 chunk 裡卻拒答 → prompt engineering", {"bullet": True}),
    ("凍結 retrieval 輸出，讓生成實驗只改生成這一層", {"bullet": True}),
    ("延遲、token、cache 命中率：redis cache、推論加速", {"bullet": True}),
], num="→", size=13)
notes(s, """總結三件事。第一，先定規則再看數據，每一階段的採用規則都在實驗前寫死，避免看了結果才改標準。
第二，看平均之前先看雜訊：1000 字元切段讓分數隨小改動洗牌，掩蓋了 ASR 的效果，這是 retrieval_opt 先處理切段的原因。
第三，retrieval_opt 照規則選出加了 reranker 的 V2，但交叉驗證顯示 70 題還不足以確認改善，資料少就要誠實。
下一步是擴充評估題目確認改善，再做 generation_opt：qwen 太保守，答案在 chunk 裡卻拒答，會從 prompt 下手，並加上 cache 和推論加速。""")
made["conclusion"] = s

# ---------------------------------------------------------------- appendix (after Thank You)
a1 = new_slide("附錄：拒答的評分修正")
table(a1, 0.8, 1.35, 8.4, [
    ["情況", "例子", "修正前", "修正後"],
    ["拒答被拆成一條陳述，判為錯誤", "baseline q43、prompt q10、q14", "約 0.12", "不變"],
    ["拒答拆不出陳述，被當成全對", "baseline q06、q28、q34、q40、q49、q80", "約 0.86–0.88", "約 0.11–0.13"],
], col_w=[2.8, 3.0, 1.3, 1.3], row_h=0.45, size=12, left_cols=(0, 1))
text(a1, 0.8, 2.95, 8.4, 2.0, [
    ("RAGAS 0.4.4 在回答拆不出陳述時，把事實分數設成 1.0（「assume perfect match」）", {"bullet": True}),
    ("同一句拒答的分數取決於 judge 怎麼拆陳述，會讓「救回拒答」的變體吃虧", {"bullet": True}),
    ("規則：回答沒有陳述、參考答案有陳述時，事實分數算 0；等於原分數 − 0.75，不必重新呼叫 judge", {"bullet": True}),
], size=12, gap=6)
notes(a1, "補充：RAGAS 的一個評分問題和修正方式，寫進 spec 的事後修訂。")

a2 = new_slide("附錄：評分成本與快取")
stat(a2, 0.8, 1.4, 2.6, "~110 萬", "tokens／每個版本", vsize=26)
stat(a2, 3.7, 1.4, 2.6, "59–64%", "輸入 token 命中 Groq prefix cache", vsize=26)
stat(a2, 6.6, 1.4, 2.6, "4–5 分", "付費 key，16 個 worker 並行", vsize=26)
text(a2, 0.8, 2.75, 8.4, 2.3, [
    ([("Groq prefix caching：", {"bold": True}), ("RAGAS 的 prompt 依序是指標說明、JSON schema、範例、本題輸入，前三段固定，同一指標的請求開頭都能命中", {})], {"bullet": True}),
    ([("本機雜湊快取：", {"bold": True}), ("每題分檢索、Faithfulness、Answer Correctness 三組，以 SHA-256 當 key；輸入沒變就不重評，中斷可續跑", {})], {"bullet": True}),
    ([("免費 key 輪替：", {"bold": True}), ("8 把免費 key 輪流、一次一個請求；付費 key 另一套程式全速跑", {})], {"bullet": True}),
], size=12, gap=6)
notes(a2, "補充：評分的成本和兩層快取。")

a3 = new_slide("附錄：刪廣告偵測器的三個版本")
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

# ---------------------------------------------------------------- assemble
sld_ids = prs.slides._sldIdLst
by_slide = {s.slide_id: el for el, s in zip(list(sld_ids), prs.slides)}
# section dividers outside the project, rebuilt in one style with their texts verbatim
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
    key = kw["title"].replace(" ", "")
    assert key in all_text(old[n]), (n, kw["title"], all_text(old[n]))
    new_div[n] = divider(src=old[n], **kw)

body = lambda n: new_div.get(n, old[n])
for n in range(1, len(slides) + 1):
    if n not in DIVIDERS and not 3 <= n <= 14:
        restyle(old[n])

order = [old[1], old[2], made["p_cover"], made["overview"], made["arch_ingest"], made["arch_query"], made["method"],
         made["roadmap"], made["dataset"], made["asr1"], made["asr2"],
         made["metrics"], made["stats"], made["baseline"], made["data_exps"], made["rule1"], made["rule2"], made["refusal"],
         made["reshuffle"], made["cv"], made["data_cv"], made["r_problem"], made["r_strategy"], made["r_variants"]]
order += [made[k] for k in ("r_results", "r_cv", "r_summary") if k in made]
order += [made["conclusion"]]
order += [body(n) for n in range(15, 54)]  # the rest of the deck up to and including Thank You
order += [a1, a2, a3]
order += [body(n) for n in range(54, len(slides) + 1)]

for sl in order:  # one background for the whole deck: the project section's white
    sl.background.fill.solid()
    sl.background.fill.fore_color.rgb = WHITE

by_slide = {s.slide_id: el for el, s in zip(list(sld_ids), prs.slides)}
order_ids = [s.slide_id for s in order]
keep_ids = set(order_ids)
dropped = [s for s in slides if s.slide_id not in keep_ids]
drop_parts = [s.part for s in dropped]
assert len(dropped) == 12 + len(DIVIDERS), len(dropped)
for el in list(sld_ids):
    sld_ids.remove(el)
for sid in order_ids:
    sld_ids.append(by_slide[sid])
for part in drop_parts:
    rid = next(r for r, rel in prs.part.rels.items() if rel.target_part is part)
    prs.part.drop_rel(rid)

prs.save(OUT)
end = order_ids.index(made["conclusion"].slide_id if False else order_ids[order.index(made["conclusion"])]) + 1
print(f"saved {OUT}: {len(order)} slides; project section = slides 3..{end} ({end - 2} slides); step4 slides: {STEP4_DONE}")
