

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
