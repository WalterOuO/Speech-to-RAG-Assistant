# 18: Judge 判定快取

**What to build:** 同一個 prompt 版本下，題目和答案完全相同的項目不必再送評：快取以 `prompt_version\nquestion\nanswer` 的 sha256 為鍵存成 JSONL，`split_cached` 把項目分成已有判定和需要送評兩組。換 prompt 版本時不共用。

Source plan: Task 10 的 JudgeCache、split_cached

**Blocked by:** 17

**Status:** **廢除**（spec RAGAS 修訂，2026-11-28）：改成 spec 5.4 的三種快取 key，見新計畫

- [ ] `test_cache_reuses_identical_answer_only_for_same_prompt_version` 通過
- [ ] `split_cached` 有測試
- [ ] `DTEST tests/` 全部通過；commit
