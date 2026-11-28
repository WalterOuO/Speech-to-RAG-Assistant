# 23: 5.2 採用規則 decide_retrieval

**What to build:** 給新舊版本的 hit、RR（以及可選的答案正確性），依 spec 5.2 回傳 adopt / keep / needs_answers 和所依據的規則：hit 顯著變好或 MRR 的 CI 下界 > 0 才考慮採用；這時沒給正確性就回 needs_answers；正確性顯著變差就 keep；都不成立時保留比較簡單的版本。

Source plan: Task 12 的 decide_retrieval

**Blocked by:** 22

**Status:** **待改寫**（spec RAGAS 修訂，2026-11-28）：採用規則改成 Context Recall → Context Precision，Answer Correctness 當護欄

- [ ] `test_decide_rule1_needs_answers_then_adopts`、`test_decide_rule2_mrr_only`、`test_decide_rejects_when_correctness_significantly_worse`、`test_decide_keeps_simpler_on_tie` 通過
- [ ] `rule` 欄位寫明依哪一條
- [ ] `DTEST tests/` 全部通過；commit `feat(eval): exact McNemar, paired bootstrap, minimum detectable gain, 5.2 adoption rule`（或只描述本票）
