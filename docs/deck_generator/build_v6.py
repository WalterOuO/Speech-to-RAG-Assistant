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


# ---------------------------------------------------------------- v6: one appendix slide on the user's hand-edited v5
EMU = 914400
S = list(prs.slides)
sl = lambda n: S[n - 1]  # numbering of the user's v5


def title_box(s):
    return next(sh for sh in s.shapes if sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05 and abs(sh.left / EMU - 0.79) < 0.05)


def title_of(s):
    return title_box(s).text_frame.text.strip()


expect = {17: "評估指標 1：ASR", 41: "ASR_opt：initial prompt 怎麼用", 42: "系統實測：上傳與提問的時間"}
for n, t in expect.items():
    assert title_of(sl(n)).startswith(t), (n, title_of(sl(n)))

# ---- new appendix slide after the initial-prompt slide: how the BM25 sparse vector is built
bm = new_slide("BM25 稀疏向量：TF 和 IDF 怎麼算")
text(bm, 0.8, 1.2, 8.4, 0.3, [("每個 chunk 同時存 dense 向量（bge-small）和 BM25 稀疏向量；TF 在容器裡算好存進去，IDF 由 Qdrant 在查詢時補上", {"size": 10.5, "color": MUTED})])

box(bm, 0.8, 1.5, 8.4, 0.7, fill=WHITE)
text(bm, 0.92, 1.53, 8.2, 0.66, [
    ([("BM25 分數　", {"bold": True, "color": DARK}), ("score(q, d) = Σ IDF(qᵢ) × TF(qᵢ, d)", {"bold": True}), ("　查詢 q 的每個詞 qᵢ 加總", {"size": 9.5, "color": MUTED})], {}),
    ([("TF　", {"bold": True, "color": DARK}), ("TF(qᵢ, d) = f × (k + 1) ÷ [ f + k × (1 − b + b × |d| ÷ avg_len) ]", {"bold": True})], {}),
    ([("IDF　", {"bold": True, "color": DARK}), ("IDF(qᵢ) = ln( (N − n + 0.5) ÷ (n + 0.5) + 1 )", {"bold": True})], {}),
], size=10.5, gap=1)

for i, (h, body) in enumerate([
    ("TF：這個詞在這個 chunk 有多重要", [
        ("f = 出現次數；|d| = chunk 的詞數（去停用詞後）", {"bullet": True}),
        ("k = 1.2：次數多快飽和。例（|d| = 60）：f = 1 → 1.46，2 → 1.75，5 → 2.00", {"bullet": True}),
        ("b = 0.75、avg_len = 256：chunk 越長分數越低。例：f = 2、|d| = 200 → 1.47", {"bullet": True}),
    ]),
    ("IDF：這個詞在整個索引有多罕見", [
        ("N = chunk 總數；n = 含這個詞的 chunk 數", {"bullet": True}),
        ("例（N = 12,752，V4 評估索引）：n = 10 → 7.10，500 → 3.24，6,000 → 0.75", {"bullet": True}),
        ("專有名詞罕見、權重高；常見詞接近 0。依目前資料計算，新上傳一集自動更新", {"bullet": True}),
    ]),
]):
    x = 0.8 + i * 4.3
    box(bm, x, 2.28, 4.1, 1.17, fill=ROW_ALT)
    text(bm, x + 0.1, 2.31, 3.9, 0.28, [(h, {"bold": True, "size": 11, "color": DARK})])
    text(bm, x + 0.1, 2.58, 3.9, 0.85, body, size=9, gap=1)

text(bm, 0.8, 3.5, 8.4, 0.25, [("每個 chunk 怎麼變成 BM25 向量（FastEmbed 的 Bm25，在 web／worker 容器的 CPU 上）", {"bold": True, "size": 10.5, "color": DARK})])
steps = [("斷詞", "去標點、切成詞"), ("過濾", "小寫、去停用詞"), ("Snowball 詞幹", "running → run"),
         ("mmh3 hash", "詞 → 維度 id"), ("算 TF", "每詞一個值"), ("寫入 Qdrant", "modifier = IDF")]
for i, (h, sub) in enumerate(steps):
    x = 0.8 + i * 1.44
    node(bm, x, 3.77, 1.2, 0.6, h, sub, fill=YELLOW_SOFT if i == 5 else WHITE, head_size=10.5, sub_size=8.5)
    if i < 5:
        arrow(bm, x + 1.21, 4.07, x + 1.43, 4.07)

box(bm, 0.8, 4.45, 8.4, 0.7, fill=YELLOW_SOFT)
text(bm, 0.92, 4.48, 8.2, 0.66, [
    ([("工具：", {"bold": True}), ("FastEmbed 0.9.1（Qdrant 開源的輕量 embedding 函式庫），經 langchain_qdrant 的 FastEmbedSparse 呼叫。「Qdrant/bm25」不是神經網路，只是停用詞表等設定檔", {})], {"bullet": True}),
    ([("查詢時：", {"bold": True}), ("問題走同樣的前 4 步，每個詞的權重都是 1；Qdrant 乘上 IDF、和 chunk 的 TF 做內積，就是 BM25 分數，再和 dense 的結果用 RRF 融合", {})], {"bullet": True}),
], size=9, gap=2)

notes(bm, """補充：混合檢索裡 BM25 那一半是怎麼來的。
先看公式。BM25 分數是查詢裡每個詞的 IDF 乘上它在這個 chunk 的 TF，全部加總。
TF 衡量這個詞在這個 chunk 有多重要。f 是出現次數，但不是線性加分：k 等於 1.2 決定多快飽和，例如 chunk 有 60 個詞時，出現 1 次是 1.46，2 次 1.75，5 次也才 2.00。b 等於 0.75 再依 chunk 長度調整，chunk 越長、分數越被壓低，因為長段落本來就容易碰到這個詞。
IDF 衡量這個詞在整個索引有多罕見。N 是 chunk 總數，n 是含這個詞的 chunk 數。以 V4 評估索引的 12,752 個 chunk 為例，只出現在 10 個 chunk 的詞 IDF 是 7.10，出現在 6,000 個 chunk 的常見詞只有 0.75。所以公司名、人名這種罕見詞權重很高，這正是 dense 向量比較弱的地方。
產生方式：用 Qdrant 開源的 FastEmbed 函式庫，模型名叫 Qdrant/bm25，但它不是神經網路，只是停用詞表等設定檔。每個 chunk 先斷詞、轉小寫去停用詞、用 Snowball 做詞幹還原，再用 mmh3 把每個詞 hash 成一個整數，當作稀疏向量的維度，值就是 TF。這些都在 web 和 worker 容器的 CPU 上算。
IDF 要知道整個 collection 有多少 chunk 含這個詞，單一 chunk 算不出來，所以 collection 建立時設定 modifier 等於 IDF，由 Qdrant 依目前存的資料在查詢時算；新上傳一集，IDF 自動更新。
查詢時，問題走同樣的斷詞、過濾、詞幹、hash，每個詞權重是 1；Qdrant 乘上 IDF、和 chunk 的 TF 做內積，就是 BM25 分數，最後和 dense 的結果用 RRF 融合。""")
bm.background.fill.solid()
bm.background.fill.fore_color.rgb = WHITE

# ---- order: the new slide right after the initial-prompt slide (v5 slide 41)
sld_ids = prs.slides._sldIdLst
el = list(sld_ids)[-1]
sld_ids.remove(el)
sld_ids.insert(41, el)
assert title_of(list(prs.slides)[41]).startswith("BM25 稀疏向量")
assert title_of(list(prs.slides)[42]).startswith("系統實測：上傳與提問的時間")
prs.save(OUT)
print(f"saved {OUT}: {len(prs.slides)} slides (was {len(S)})")
