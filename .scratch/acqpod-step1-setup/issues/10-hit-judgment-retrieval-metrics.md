# 10: 命中判定和 retrieval 指標

**What to build:** 給定證據 span 群組和依名次排列的檢索結果，算出第一個命中名次：前 r 名內每個群組都有一個 span 在同一集的某個 chunk 上 token coverage ≥ 門檻。coverage 用 ASR 計分共用的 `tokens()` 正規化、計入重複次數、與順序無關。由各題名次算出 hit@1/3/5 和 MRR。也能讀凍結的證據檔和 config。

Source plan: Task 6

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] plan 列出的 coverage、first_hit_rank（每個群組、群組內任一替代、同一集、低於門檻、無證據 ValueError）、retrieval_summary 測試全部通過
- [ ] `load_evidence` 依 qid 和 group 分組；`load_config` 讀 frozen config
- [ ] `DTEST tests/` 全部通過
- [ ] commit `feat(eval): token-coverage hit judgment and retrieval metrics`
