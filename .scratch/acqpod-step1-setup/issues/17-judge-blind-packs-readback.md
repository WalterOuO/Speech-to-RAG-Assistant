# 17: Judge 盲評包和嚴格讀回

**What to build:** 把要評的答案打成盲評包：依 seed 打亂、配匿名 8 位 hex id、每包 ≤ 200 筆，repo 外的評分資料夾只放 INSTRUCTIONS.md（評分 prompt v1）和只含 id/question/human_answer/answer 的待評檔；結果資料夾另存 id 對照和包的中繼資料。讀回 judge 寫的判定時：空行忽略、小寫判定接受；非 JSON、未知 id、重複 id、不合法判定一次收集後報錯；缺漏的 id 交給呼叫端補評。成功時把判定複製進結果並記下評分日期。

Source plan: Task 10 的 pack.py（不含快取）、prompts/v1.md；Review Focus 4

**Blocked by:** None (can start immediately)

**Status:** **廢除**（spec RAGAS 修訂，2026-11-28）：judge 改成 Groq API，不再打評分包

- [ ] `test_pack_is_blind_shuffled_and_split`（450 筆→3 包、欄位只有四個、不洩漏 key、同 seed 同順序、INSTRUCTIONS 等於 v1、mapping 450 筆）通過
- [ ] `test_readback_accepts_lowercase_and_blank_lines_and_reports_missing` 通過
- [ ] `test_readback_rejects_duplicate_unknown_bad_verdict_and_non_json`（一個錯誤列出四個問題）通過
- [ ] prompts/v1.md 內容符合 plan 的 CORRECT/INCORRECT 定義、只讀寫兩個檔、輸出格式
- [ ] `DTEST tests/` 全部通過；commit
