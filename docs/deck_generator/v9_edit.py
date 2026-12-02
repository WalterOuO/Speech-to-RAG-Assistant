

# ---------------------------------------------------------------- v10: ASR speed in the notes of slide 54 (v9)
EMU = 914400
S = list(prs.slides)
assert len(S) == 157, len(S)
s = S[53]
title = next(sh for sh in s.shapes if sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05).text_frame.text.strip()
assert title == "系統實測：上傳與提問的時間", title

OLD = "ASR 只要 55 秒。"
NEW = ("ASR 只要 55 秒。換算成速度，每分鐘音檔約 0.57 秒，大約是 105 倍速。"
       "不過只有 ASR 大致跟音檔長度成正比：載入 turbo 是固定成本，摘要至少要呼叫 qwen 兩次，"
       "所以短音檔不能用這個速度直接換算總時間。")
hits = [r for p in s.notes_slide.notes_text_frame.paragraphs for r in p.runs if OLD in r.text]
assert len(hits) == 1, len(hits)
hits[0].text = hits[0].text.replace(OLD, NEW)

# ---- new appendix slide after 38 (評分總表): the pre-registered re-test of `prompt` on V4 (2026-12-02)
t38 = next(sh for sh in S[37].shapes if sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05).text_frame.text.strip()
assert t38 == "評分總表：九個版本", t38

ns = new_slide("ASR 重測：prompt 放在 V4 上")
text(ns, 0.8, 1.22, 8.4, 0.3, [("懷疑 ASR_opt 被切點洗牌蓋過，所以先凍結規則，再在 V4 架構上只重測 prompt 一次",
                               {"size": 11, "color": MUTED})])
t = table(ns, 0.8, 1.62, 8.4, [
    ["指標", "V4", "V4+prompt", "差（個百分點）\n以集數重抽 95% CI", "角色"],
    ["Context Recall", "86.0%", "83.8%", "−2.1\n[−10.7, +6.0]", "主要：區間要整段 > 0"],
    ["Context Precision", "79.0%", "79.6%", "+0.6\n[−6.4, +8.7]", "只報告"],
    ["Answer Correctness", "62.9%", "59.7%", "−3.3\n[−8.2, +1.2]", "護欄：不能顯著變差"],
    ["Faithfulness（n=67）", "85.8%", "85.6%", "−0.2\n[−5.9, +5.7]", "護欄：不能顯著變差"],
], col_w=[1.9, 0.95, 1.1, 1.95, 2.5], size=10.5, head_size=10.5, row_h=0.5, bold_cols=(0,), left_cols=(0, 4),
    highlight={1})
box(ns, 0.8, 4.28, 8.4, 0.78, fill=YELLOW_SOFT, line=None)
text(ns, 0.95, 4.33, 8.1, 0.7, [
    ("判定：不成功，ASR 維持 baseline", {"bold": True, "size": 11.5, "color": DARK}),
    ("洗牌確實變少：CR 有變化的題目從 34 題降到 7 題；但剩下 3 題變好、4 題變差，互相抵銷。"
     "prompt 改對的專有名詞只占 0.32%，碰不到答案", {"size": 10})], gap=2)
footnote(ns, "摘要沿用 V4 的，只讓 chunk 內文不同；拒答 3 → 6 題。只比這一次、只看 CR，不需多重比較校正。")
notes(ns, """補充：結論頁提到 ASR 優化大多被切點洗牌蓋過，這頁是我回頭驗證的結果。
ASR_opt 當時用 1000 字元切段，前面改一個字，後面切點全部移動，分數被洗牌雜訊淹沒。V4 改成句子邊界切段，再加上 reranker 和前後段視窗，可能比較不受洗牌影響，所以我在 V4 架構上重測 prompt。只選 prompt，因為它不需要 LLM 校正、上傳成本最低，專有名詞也有改善。
為了避免多試幾次碰巧顯著，我在看結果之前先把規則凍結：只比 V4 加 prompt 對 V4 這一次；主要指標只有 Context Recall，以集數重抽的 95% 信賴區間要整段大於 0 才算成功；Answer Correctness 和 Faithfulness 只當護欄，不能顯著變差；Context Precision 只報告。摘要沿用 V4 的，讓兩邊只有 chunk 內文不同。
結果不成功。CR 平均反而少 2.1 個百分點，區間從負 10.7 到正 6.0，包含 0；兩個護欄都沒有顯著變差。
有一件事確實改善了：CR 有變化的題目從 ASR_opt 時的 34 題降到 7 題，代表 V4 的架構對洗牌穩定很多。但剩下的 7 題是 3 題變好、4 題變差，互相抵銷。
所以瓶頸不在洗牌，而在 prompt 改對的地方太少：改對的專有名詞只占全部出現次數的 0.32%，答案關鍵詞完全沒變，碰不到答案。ASR 維持 baseline。拒答從 3 題變 6 題，AC 少 3.3 個百分點，但都沒有到顯著。""")

sld = prs.slides._sldIdLst
el = list(sld)[-1]
sld.remove(el)
list(sld)[37].addnext(el)

S2 = list(prs.slides)
assert len(S2) == 158, len(S2)


def rep_n(s, old, new, n):
    """Replace `old` in every paragraph of the slide's shapes and notes; exactly `n` paragraphs must hold it."""
    frames = [sh.text_frame for sh in s.shapes if sh.has_text_frame] + [s.notes_slide.notes_text_frame]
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


# page references: the user's v9 already pointed one page early; with the new slide 39 everything after 38 moves by one
rep_n(S2[35], "第 55–56 頁", "第 57–58 頁", 1)   # 結論: 提問優先的設計 (改進方向 1、2)
rep_n(S2[35], "第 55、56 頁", "第 57、58 頁", 1)
rep_n(S2[56], "第 43 頁", "第 56 頁", 3)           # 改進方向 1 → 系統實測：上傳期間提問的延遲
for n, want in ((38, "評分總表：九個版本"), (39, "ASR 重測：prompt 放在 V4 上"), (40, "ASR 模型選型：VAD 切段"),
                (55, "系統實測：上傳與提問的時間"), (56, "系統實測：上傳期間提問的延遲"),
                (57, "改進方向 1：提問為什麼慢，先從模型下手"), (58, "改進方向 2：系統設計，提問優先")):
    got = next(sh for sh in S2[n - 1].shapes if sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05).text_frame.text.strip()
    assert got == want, (n, got)

prs.save(OUT)
print("saved", OUT)
