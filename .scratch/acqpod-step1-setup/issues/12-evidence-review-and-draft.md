# 12: 證據審查：render 和 freeze 程式，加 LLM 草擬

**What to build:** 證據草稿可以 render 成給使用者審查的 Markdown（題目、標準答案、每個 span 加前後 200 字上下文、草擬的 flags/note、三項檢查標準），也可以凍結成帶字元起訖位置的 span。凍結時一次收集所有問題（未確認、未知 flag、沒 flag 卻沒證據、span 不在參考稿或出現多次、集數不在 27 集內），逐行列出題號和原因。實作者逐題草擬 80 題證據，`confirmed` 一律留 false。

Source plan: Task 7 的 review.py、Step 6–7；Review Focus 2

**Blocked by:** 10, 11

**Status:** done → **廢除**（spec RAGAS 修訂，2026-11-28）：證據草稿不再使用；12 題旗標先另存成 frozen/excluded.json 再刪除

80 題都草擬了，所有 span 都通過「逐字、在該集剛好出現一次」的檢查（只剩 confirmed=false）。12 題加了 flag：q11、q32、q57、q63、q72（ambiguous_wording），q12、q37、q61、q69（answer_not_unique），q15、q54、q62（answer_not_in_transcript）。q62 沒有證據。

- [x] freeze 的五個測試（含 `test_freeze_rejects_text_not_found_or_repeated` 一個錯誤列出兩個 qid）通過
- [x] `review render` / `review freeze` CLI
- [x] 80 題草稿：span 逐字複製 1–3 句、替代說法同群組、多事實分群組、flags 附理由
- [x] 產出 evidence_review.md
- [x] `DTEST tests/` 全部通過（92 passed）；commit `feat(eval): evidence candidates and draft labels for review`
