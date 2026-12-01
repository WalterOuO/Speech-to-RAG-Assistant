# 05: 實驗 3：qwen3:8b 校正

**What to build:** `llm_correct.py`：
- 逐字稿切成約 300 字的段落，用 v1 prompt 加詞表（前 60 個詞表詞加該集標題），請 qwen3:8b 校正拼字。
- 去掉 `<think>` 標記；字數變化超過 5% 的段落退回原文。
- CLI 可以續跑，並寫出 `stats.json`（總段落數、退回數）。

Source plan: Task 5；Review Focus 2

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] `test_split_paragraphs_roundtrip_and_size`、`test_paragraph_reverted_when_word_count_changes_over_5_percent`、`test_think_tags_stripped`、`test_prompt_contains_terms_and_excerpt` 通過
- [ ] commit
