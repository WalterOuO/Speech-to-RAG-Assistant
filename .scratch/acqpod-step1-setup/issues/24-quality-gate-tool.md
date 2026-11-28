# 24: 題目把關的純函式和 CLI

**What to build:** 題目品質把關的工具：找出 3 次跑 hit@5 不一致的題目、3 次判定不全相同的題目、依不穩定題數決定之後每個答案評幾次（≤ 8 → 1，否則 3）、把 flagged 和不穩定合併成排除提案（同題原因合併、依 qid 排序）。CLI 有 `pack`（每次跑各一包、不用快取、key 是 `<run>:<qid>`）、`collect`、`freeze` 三個子命令。

Source plan: Task 13 Step 1–2

**Blocked by:** 16, 17

**Status:** **廢除**（spec RAGAS 修訂，2026-11-28）：不做穩定性檢查

- [ ] `test_unstable_lists_questions_with_mixed_verdicts`、`test_decide_votes_boundary`、`test_retrieval_differences`、`test_exclusion_proposal_merges_reasons` 通過
- [ ] `pack` / `collect` / `freeze` 子命令
- [ ] `DTEST tests/` 全部通過；commit
