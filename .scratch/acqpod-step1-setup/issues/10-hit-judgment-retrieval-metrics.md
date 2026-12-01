# 10: 命中判定和 retrieval 指標

**What to build:** 給定證據 span 群組和依名次排列的檢索結果，算出第一個命中名次：前 r 名內每個群組都有一個 span 在同一集的某個 chunk 上 token coverage ≥ 門檻。coverage 用 ASR 計分共用的 `tokens()` 正規化、計入重複次數、與順序無關。由各題名次算出 hit@1/3/5 和 MRR。也能讀凍結的證據檔和 config。

Source plan: Task 6

**Blocked by:** None (can start immediately)

**Status:** done → **廢除**（spec RAGAS 修訂，2026-11-28）：hit 判定不再使用，程式會刪除

- [x] plan 列出的 coverage、first_hit_rank（每個群組、群組內任一替代、同一集、低於門檻、無證據 ValueError）、retrieval_summary 測試全部通過
- [x] `load_evidence` 依 qid 和 group 分組（加了一個分組測試）；`load_config` 讀 frozen config（未測，檔案在 14 才建立）
- [x] `DTEST tests/` 全部通過（80 passed）
- [x] commit `feat(eval): token-coverage hit judgment and retrieval metrics`
