# 05: 採用判斷函式與實驗 1（initial_prompt / hotwords）

**What to build:** 依實驗前固定的採用標準，比較候選變體與 baseline 的合計分數，回傳是否採用與理由（比較前差值四捨五入到小數第 4 位）。並實際跑 prompt 與 hotwords 兩個變體的轉錄與計分。

Source plan: `docs/superpowers/plans/2026-11-28-acqpod-asr-stage.md`（Task 5）

**Blocked by:** 04

**Status:** superseded（spec 2026-11-28 改版為 27 集 speech RAG，由新計畫的 ticket 取代）

- [ ] 計畫中 7 個採用規則測試通過
- [ ] prompt、hotwords 各有 4 集轉錄、timing、scores
- [ ] commit
