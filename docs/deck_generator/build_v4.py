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


# ---------------------------------------------------------------- v4 edits on top of the user's v3


def label(s, x, y, num, t, w=8.0):
    badge(s, x, y, num, d=0.3, size=11)
    text(s, x + 0.4, y - 0.02, w, 0.34, [(t, {"bold": True, "size": 13, "color": DARK})], anchor=MSO_ANCHOR.MIDDLE)


def head_h(t, h=0.32):
    t.rows[0].height = Inches(h)


assert any(sh.has_text_frame and "架構設計的考量" in sh.text_frame.text for sh in slides[12].shapes)
assert any(sh.has_text_frame and "評估指標 2：RAGAS" in sh.text_frame.text for sh in slides[14].shapes)
assert any(sh.has_text_frame and "RAGAS 怎麼算：Context Precision" in sh.text_frame.text for sh in slides[15].shapes)

arch = []

# ---- 1. requirements + hardware budget
s = new_slide("系統架構設計 1：需求與硬體預算")
label(s, 0.8, 1.3, "1", "需求分析：誰最不能排隊")
t = table(s, 0.8, 1.68, 8.4, [
    ["問題", "這個專案的答案", "影響設計"],
    ["誰最不能排隊？", "提問：使用者盯著畫面", "提問走同步路徑，不排在上傳後面；同時發生時允許變慢"],
    ["哪條路徑可以慢？", "上傳：背景處理，晚幾分鐘沒關係", "重的工作都往上傳放，非同步執行"],
    ["輸入最大多少？", "最長一集 4.29 小時", "決定時長上限"],
    ["資料能不能出本機？", "不能，產品全部地端", "模型只能在本機跑，硬體預算固定"],
], col_w=[1.75, 2.55, 4.1], row_h=0.28, size=10, head_size=10, left_cols=(0, 1, 2), bold_cols=(0,))
label(s, 0.8, 3.25, "2", "硬體資源盤點與平台限制")
table(s, 0.8, 3.63, 8.4, [
    ["資源", "帳面上", "實際能用"],
    ["GPU 顯存", "8 GB（RTX 5060）", "約 7.4–7.8 GB：Windows 本身用掉 0.3–0.7 GB"],
    ["RAM", "32 GB", "Docker 只能用約 15.8 GB：WSL2 預設只分到主機的一半"],
    ["平台規則", "—", "顯存不夠時，NVIDIA 驅動把資料溢出到系統 RAM：不 OOM，但變慢；Ollama 跑在 Windows 上，不佔 WSL2 額度"],
], col_w=[1.2, 1.7, 5.5], row_h=0.32, size=10, head_size=10, left_cols=(0, 1, 2), bold_cols=(0,))
notes(s, """系統架構設計我分成幾步，每一步都從約束推出設定。
第一步先定需求，決定誰不能等。提問時使用者盯著畫面，如果資源不夠、一定要有人排隊，最不能排隊的是提問；上傳在背景跑，晚幾分鐘沒關係。但只有一張 8 GB 顯卡，提問和上傳同時發生時，我接受提問變慢，只要它不必等上傳做完。上傳是背景處理，晚幾分鐘沒關係，所以重的工作都往上傳放。最長的一集是 4.29 小時，決定了時長上限。資料不能出本機，所以模型只能在本機跑，硬體預算是固定的。
第二步盤點硬體預算，而且要包括平台的隱藏規則。8 GB 顯卡扣掉 Windows 本身，實際約 7.4 到 7.8 GB。32 GB 的 RAM，Docker 只能用一半左右，因為 WSL2 預設只分到主機的一半。最容易忽略的是平台規則：顯存不夠時，NVIDIA 驅動會把資料溢出到系統 RAM，不會 OOM，但會變慢。另外 Ollama 跑在 Windows 上，不佔 WSL2 的額度。""")
arch.append(s)

# ---- 2. measure first, then place
s = new_slide("系統架構設計 2：先實測，再決定放哪裡")
label(s, 0.8, 1.3, "3", "資源實測與裝置配置")
t = table(s, 0.8, 1.68, 8.4, [
    ["元件", "實測高峰", "隨輸入成長？", "放哪裡", "理由"],
    ["qwen3:8b（Q4）", "顯存 5.77 GiB", "固定", "GPU", "最重，提問要快"],
    ["turbo（ASR）", "顯存：常駐約 2.3 GB，轉錄中約 2.6–3.2 GB（推算）；RAM：0.2 GB + 每小時 1.06 GB",
     ("RAM 隨音檔時長線性成長", RED), "GPU", "轉錄量大，放 CPU 太慢"],
    ["reranker", "RAM 約 1.6 GB", "固定", "CPU", "每題 1.32 秒，在 2 秒門檻內，不和 qwen 搶 GPU"],
    ["embedding、BM25", "不大", "固定", "CPU", "小模型，CPU 就夠"],
], col_w=[1.5, 2.9, 1.35, 0.7, 1.95], row_h=0.42, size=10, head_size=10, left_cols=(0, 1, 2, 4), bold_cols=(0,))
head_h(t)
for x, h, body in [
    (0.8, "GPU 加總放不下：已知的取捨", [
        ("turbo 2.6–3.2 + qwen 約 6.2 ≈ 8.8–9.4 GB，超過 8 GB", {"bullet": True}),
        ("同時發生時溢出 1.6–2.0 GB：提問慢 5–7 倍，但不必排在上傳後面（符合需求 1）", {"bullet": True}),
        ("改進：轉錄完先卸載 turbo，或用 GPU 鎖讓提問先跑", {"bullet": True}),
    ]),
    (5.1, "一定要實測，不能推算", [
        ("turbo 的 RAM：推算解碼後每小時 0.23 GB，實測每小時 1.06 GB，差 4 倍多", {"bullet": True}),
        ("這個斜率決定了第 5 步的時長上限和 worker 記憶體上限", {"bullet": True}),
    ]),
]:
    box(s, x, 3.88, 4.1, 1.15, fill=ROW_ALT)
    text(s, x + 0.12, 3.93, 3.9, 0.3, [(h, {"bold": True, "size": 12, "color": DARK})])
    text(s, x + 0.12, 4.22, 3.9, 0.8, body, size=9.5, gap=1)
notes(s, """第三步，先實測每個元件，再決定它放 GPU 還是 CPU。每個元件要回答兩個問題：高峰用多少，用量是固定的還是會跟著輸入成長。
qwen 量化後顯存 5.77 GiB，是固定的，而且提問要快，所以放 GPU。turbo 的顯存常駐約 2.3 GB，轉錄時約 2.6 到 3.2 GB，這是從同時跑的實驗推算的；它的 RAM 會隨音檔時長線性成長，每小時約 1.06 GB，這是最需要管的一項。reranker 和 embedding 放 CPU，reranker 每題 1.32 秒，在 2 秒門檻內，也不和 qwen 搶顯卡。
把 GPU 上的兩個模型加起來，約 8.8 到 9.4 GB，超過 8 GB。實測上傳和提問同時發生時，會溢出 1.6 到 2.0 GB 到共享 GPU 記憶體，提問慢 5 到 7 倍，但提問不必等上傳做完，這正是第一步定的取捨。要讓提問更快，可以在轉錄完先卸載 turbo 再寫摘要，或用 GPU 鎖讓提問先跑。
另外這一步一定要實測：我一開始推算 turbo 解碼後每小時只要 0.23 GB，實測是 1.06 GB，差了 4 倍多，而這個斜率決定了後面的上限。""")
arch.append(s)

# ---- 3. sync vs async
s = new_slide("系統架構設計 3：切開同步和非同步路徑")
label(s, 0.8, 1.3, "4", "架構元件與設計依據")
for x, h, sub, fill in [
    (0.8, "提問（同步）", "使用者在等 → 只做檢索、rerank、qwen 回答一次", YELLOW_SOFT),
    (5.1, "上傳（非同步）", "背景處理 → 轉錄、切塊、寫摘要都放這裡", ROW_ALT),
]:
    box(s, x, 1.72, 4.1, 0.72, fill=fill)
    text(s, x + 0.12, 1.76, 3.9, 0.3, [(h, {"bold": True, "size": 12, "color": DARK})])
    text(s, x + 0.12, 2.06, 3.9, 0.35, [(sub, {"size": 10})])
t = table(s, 0.8, 2.6, 8.4, [
    ["設計", "從哪個約束推出來"],
    ["Celery + Redis：上傳後馬上回 processing，前端輪詢 /status", "轉錄要好幾分鐘（96 分鐘的音檔約 5 分鐘），HTTP 不能一直等"],
    ["worker concurrency = 1：多個上傳排隊", "8 GB 顯卡一次只承受一個 turbo"],
    ["web 和 worker 分成兩個容器", "資源特性不同：worker 用 GPU、跑很久、RAM 隨音檔成長；web 要低延遲。記憶體上限要分開設"],
    ["每集摘要在上傳時用 qwen 寫一次，存進索引", "提問時不必再多呼叫 LLM，提問延遲不會因為摘要變長"],
], col_w=[3.6, 4.8], row_h=0.47, size=10, head_size=10, left_cols=(0, 1), bold_cols=(0,))
head_h(t)
notes(s, """第四步才輪到大家熟悉的架構元件，而它們都是從前面的約束推出來的。
提問是同步路徑，使用者在等，所以只做檢索、rerank 和 qwen 回答一次。上傳是非同步路徑，重的工作都放這裡。
轉錄要好幾分鐘，96 分鐘的音檔大約 5 分鐘，HTTP 不能一直等，所以用 Celery 加 Redis，上傳後馬上回 processing，前端再輪詢狀態。
worker 的 concurrency 設 1，因為 8 GB 顯卡一次只承受一個 turbo，多個上傳就排隊。
web 和 worker 分成兩個容器，因為兩者資源特性不同：worker 用 GPU、跑很久、RAM 會隨音檔成長；web 要低延遲。分開才能各自設記憶體上限。
每集的摘要在上傳時就用 qwen 寫好存進索引，提問時不用再多呼叫 LLM，所以摘要不會讓提問變慢。""")
arch.append(s)

# ---- 4. input limits + docker-compose
s = new_slide("系統架構設計 4：輸入與記憶體上限")
label(s, 0.8, 1.3, "5", "輸入限制", w=3.4)
t = table(s, 0.8, 1.68, 3.75, [
    ["依目前情況推導", "上限"],
    ["最長一集 4.29 小時；worker RAM 高峰 0.2 + 1.06 × 4.5 ≈ 5.0 GB，放得進 7G", "時長 ≤ 4.5 小時"],
    ["4.5 小時 × 256 kbps（常見最高的 mp3 位元率）或 16 kHz 單聲道 wav ≈ 518 MB；再留約 15% 給標籤和誤差", "檔案 ≤ 600 MB"],
    ["只擋大小擋不住長音檔：600 MB 的 128 kbps mp3 約 10 小時", "兩個都檢查"],
], col_w=[2.6, 1.15], row_h=0.62, size=9, head_size=10, left_cols=(0,), bold_cols=(1,))
head_h(t, 0.3)
label(s, 4.75, 1.3, "6", "容器記憶體配置（docker-compose）", w=4.0)
t = table(s, 4.75, 1.68, 4.45, [
    ["服務", "計算", "上限"],
    ["redis", "只存任務佇列和狀態（檔名、task id），量很小；給固定的保守值", "512M"],
    ["qdrant", "實測佔用 134 MiB（含評估的 7.3 萬點）；其餘是可回收的頁面快取", "1G"],
    ["web", "reranker 實測高峰約 1.6 GB，加上同時兩題和伺服器本身", "3G"],
    ["worker", "0.2 + 1.06 × 4.5 ≈ 5.0 GB（4.29 小時實測 5.1 GB），再留約 2 GB", "7G"],
    ["frontend", "實測 600 MB 上傳高峰 2,395 MiB（約檔案的 4 倍），再留約 0.7 GB", "3G"],
    ["合計", "≤ WSL2 約 15.8 GB（主機 32 GB 的一半），留約 8%", "14.5G"],
], col_w=[0.75, 3.05, 0.65], row_h=0.4, size=9, head_size=10, left_cols=(0, 1), bold_cols=(0, 2), highlight=(4, 5, 6))
head_h(t, 0.3)
footnote(s, "以上設定已套用到系統（2026-12-01），超過上限的上傳會被拒絕並刪檔。")
notes(s, """第五步，從目前的情況推導輸入上限，把會跟著輸入成長的東西關起來。最長一集是 4.29 小時，worker 的 RAM 高峰是 0.2 GB 加每小時 1.06 GB，4.5 小時約 5.0 GB，放得進 7G，所以時長上限是 4.5 小時。
檔案大小的上限從時長推回來：4.5 小時的音檔用常見最高的 256 kbps mp3 存，或存成 16 kHz 單聲道的 wav，都大約 518 MB。上限設 600 MB，涵蓋它們，再留約 15% 給標籤和誤差；後端是分段寫入磁碟，web 的 RAM 不會跟著檔案變大。時長和大小要同時檢查，因為只擋大小擋不住長音檔，600 MB 的 128 kbps mp3 約 10 小時。
第六步把每個容器的上限算出來，寫進 docker-compose。redis 只存任務佇列和狀態，量很小，給固定的 512M。qdrant 實測真正佔用的只有 134 MiB，連評估用的 7.3 萬個點都算進去；其餘是可以回收的頁面快取，給 1G。web 要在 CPU 上跑 reranker，實測高峰約 1.6 GB，加上同時兩題和伺服器本身，給 3G。worker 用時長上限算出約 5.0 GB，最長那集實測 5.1 GB，再留約 2 GB，給 7G。frontend 我實際用 600 MB 的檔案走完一次上傳，高峰 2,395 MiB，約是檔案的 4 倍，因為 Streamlit 會把整個檔案放在記憶體，送出時 requests 又複製一份；原本的 2G 撐不住，所以改成 3G。
合計 14.5G，放進 WSL2 約 15.8 GB 的額度，還有約 8% 的餘裕；放不下就要回頭降低上限，或調整 .wslconfig。這些設定都已經套用到系統。""")
arch.append(s)

# ---- slide 15: RAGAS table -> meaning + how it is computed
s15 = slides[14]
old_tbl = next(sh for sh in s15.shapes if sh.has_table)
tx, ty = old_tbl.left / 914400, old_tbl.top / 914400
old_tbl._element.getparent().remove(old_tbl._element)
t = table(s15, tx, ty, 8.4, [
    ["指標", "階段", "比對什麼", "意義", "怎麼算"],
    ["Context Recall", "檢索", "標準答案 ↔ 5 個 chunk", "答案需要的資訊有沒有被找回來；沒找回來，後面的 LLM 再強也答不對",
     "標準答案的陳述中，chunk 裡找得到依據的比例"],
    ["Context Precision", "檢索", "標準答案 ↔ 每個 chunk", "有用的 chunk 有沒有排在前面，不被雜訊蓋過",
     "每個有用 chunk 名次上的 Precision@k 取平均"],
    ["Faithfulness", "生成", "qwen 回答 ↔ 5 個 chunk", "qwen 有沒有編造：說的話是否都有 chunk 當根據，不管答得對不對",
     "回答的陳述中，能從 chunk 推得的比例"],
    ["Answer Correctness", "生成", "qwen 回答 ↔ 標準答案", "最後的回答對不對、完不完整",
     "0.75 × 事實 F1 + 0.25 × 語意相似度"],
], col_w=[1.45, 0.55, 1.6, 2.75, 2.05], row_h=0.46, size=10, head_size=10, left_cols=(0, 2, 3, 4), bold_cols=(0,))
head_h(t, 0.3)
notes(s15, """RAG 的品質用 RAGAS 評估。它的做法是 LLM-as-a-judge：每個指標有固定的 prompt，請 judge 逐條判斷，再用 RAGAS 的公式算成分數，分數不是 judge 自己給的。
四個指標可以從「比對什麼」來分。Context Recall 拿標準答案去比檢索到的 5 個 chunk，看答案需要的資訊有沒有被找回來；如果沒找回來，後面的 LLM 再強也答不對。Context Precision 一樣是標準答案對 chunk，但看的是有用的 chunk 有沒有排在前面。
Faithfulness 比的是 qwen 自己的回答和 chunk，看 qwen 有沒有編造，它不管答案對不對，只管說的話有沒有根據。Answer Correctness 拿 qwen 的回答和標準答案比，看最後的回答對不對、完不完整。
前兩個評檢索，只看題目、chunk 和標準答案，不看 qwen 的回答，所以拒答不影響它們。每個指標詳細的算法和實際例子放在補充頁。
下面是評分的設定。judge 是 Groq 上的 gpt-oss-120b，和被評的 qwen 是不同的模型；temperature 設 0，讓判斷盡量固定；max_tokens 調到 4096，因為 gpt-oss 會先花 token 推理，RAGAS 預設的 1024 會被截斷。
派發方面，用付費 key 開 16 個 worker 同時評，整體限速在每分鐘 25 萬 tokens 的額度內；遇到 429 依 retry-after 自動重試。一個版本 70 題、每題 11 次呼叫，約 110 萬 tokens，4 到 5 分鐘評完。""")

# ---- reorder: arch slides replace slide 13; slide 16 dropped
drop = [slides[12], slides[15]]
sld_ids = prs.slides._sldIdLst
by_id = {s.slide_id: el for el, s in zip(list(sld_ids), prs.slides)}
order = slides[:12] + arch + slides[13:15] + slides[16:]
order_ids = [sl.slide_id for sl in order]
for el in list(sld_ids):
    sld_ids.remove(el)
for sid in order_ids:
    sld_ids.append(by_id[sid])
for sl in drop:
    rid = next(r for r, rel in prs.part.rels.items() if rel.target_part is sl.part)
    prs.part.drop_rel(rid)
for sl in arch:
    sl.background.fill.solid()
    sl.background.fill.fore_color.rgb = WHITE
prs.save(OUT)
print(f"saved {OUT}: {len(order)} slides (was {len(slides)})")
