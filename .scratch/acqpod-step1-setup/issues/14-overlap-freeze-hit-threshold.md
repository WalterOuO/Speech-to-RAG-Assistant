# 14: 證據在 ASR 稿的重疊度分布，凍結命中門檻

**What to build:** 用和 collection 相同的切段，算每個凍結證據 span 在 baseline ASR chunk 上的最佳 coverage 和「距離 > 1 的 chunk 中最高 coverage」（誤判命中風險）。產出分布表、低於門檻的 span 清單（附 ASR chunk 開頭）、runner_up 超過門檻的數量。實作者依此決定命中門檻、寫明理由和兩種錯誤數，寫進 frozen config 並回報使用者（不必等回覆）。

Source plan: Task 8

**Blocked by:** 03, 08, 10, 13

**Status:** **廢除**（spec RAGAS 修訂，2026-11-28）：不再有 span 和命中門檻

- [ ] `test_span_overlaps_best_and_runner_up_skip_neighbours`、`test_overlap_markdown_lists_spans_below_threshold` 通過
- [ ] 用 0.5 跑一次 overlap CLI
- [ ] overlap.md 開頭寫明選定門檻、理由、兩種錯誤各幾個 span
- [ ] `frozen/config.json` = `{"hit_threshold": T}`
- [ ] 回報使用者；`DTEST tests/` 全部通過；commit
