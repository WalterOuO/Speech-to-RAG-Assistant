# 15: RAG 評估執行器

**What to build:** 一個 CLI 對指定 collection 跑 80 題：用產品的 `retrieve` 和 `generate`（固定 temperature 0.0、seed 42），逐題記下排名後的 chunk（rank 從 1、集數名去副檔名、chunk_id、文字）和答案，並記錄執行設定（collection、k、模型、取樣、UTC 時間、git HEAD 或 null）。collection 不存在或是空的時直接報錯，不會悄悄建出空 collection。

Source plan: Task 9 的 run.py；Review Focus 1

**Blocked by:** 01, 05

**Status:** **保留，待依新計畫調整**（spec RAGAS 修訂，2026-11-28）：RAGAS 需要逐題的 contexts 和答案；可能要加「只檢索、不生成」模式

- [ ] `test_require_collection_rejects_missing_and_empty`（不存在、空、1 點）通過
- [ ] `test_run_questions_records_ranked_chunks_and_answer` 通過
- [ ] CLI 寫出 answers.jsonl 和 run.json
- [ ] `DTEST tests/` 全部通過；commit
