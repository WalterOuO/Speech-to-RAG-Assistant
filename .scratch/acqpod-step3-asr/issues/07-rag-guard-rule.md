# 07: RAG 護欄規則（規則 2）

**What to build:** `compare.py` 加 `guard(recall, correctness)` 和 `--rule asr`：Context Recall 和 Answer Correctness 都沒有顯著變差才採用；沒給答案時回 `needs_answers`。

Source plan: Task 7

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] guard 的參數化測試和 `--rule asr` 的 CLI 測試通過
- [ ] commit
