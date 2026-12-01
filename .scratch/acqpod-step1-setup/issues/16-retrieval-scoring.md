# 16: retrieval 計分

**What to build:** 對一次 RAG 評估的結果，用凍結證據和命中門檻算出逐題第一個命中名次和摘要（hit@1/3/5、MRR、skipped 數、threshold）。沒有證據或在略過清單裡的題目不計分；`--skip-flagged` 略過 flagged 清單裡的題目。

Source plan: Task 9 的 score.py

**Blocked by:** 10, 15

**Status:** **廢除**（spec RAGAS 修訂，2026-11-28）：改成 RAGAS 評分，見新計畫

- [ ] `test_score_run_skips_listed_and_unlabelled_questions` 通過
- [ ] CLI 寫出 retrieval.jsonl、retrieval.json、retrieval.md
- [ ] `DTEST tests/` 全部通過；commit `feat(eval): RAG eval runner with fixed sampling and retrieval scoring`
