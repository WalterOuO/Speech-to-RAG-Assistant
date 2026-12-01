# 03: 🧑 答案關鍵詞：起草、驗證工具、人工確認後凍結

**What to build:**
- `keywords.py` 的 `validate_keywords(draft, answers)`：每個關鍵詞經正規化後，都必須是該題 `human_answer` 的連續片段（防偷看答案）。
- CLI `freeze`：有錯就列出全部錯誤，不寫檔；檔案已存在就拒絕覆寫。
- 實作者只讀 `human_answer`，為 80 題起草關鍵詞，寫成 `eval/results/03-asr/answer_keywords_draft.json`。
- 使用者確認後，凍結成 `eval/acqpod/frozen/answer_keywords.json`。

Source plan: Task 3；Review Focus 1

**Blocked by:** None (can start immediately)；凍結那一步要等使用者

**Status:** ready-for-agent（Step 1–6 可以先做；Step 7–8 需要使用者）

- [ ] `test_freeze_rejects_keyword_not_in_human_answer`、`test_keywords_match_after_normalization`、`test_unknown_qid_and_empty_keywords_reported` 通過
- [ ] 80 題草稿通過 `validate_keywords`；commit 工具和草稿
- [ ] 停下來等使用者確認 → freeze → commit
