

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
