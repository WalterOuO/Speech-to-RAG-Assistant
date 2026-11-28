# 11: 證據候選產生器

**What to build:** 對每題，從本集參考稿找出最相關的 3 句窗（依 question∪answer 非停用詞命中種類數排序），並在其他集數找出含全部答案關鍵字（數字或大寫開頭的 token）的段落。CLI 產出 80 列候選和一份證據草稿骨架（已存在時拒絕覆寫），供下一張票草擬證據。

Source plan: Task 7 的 candidates.py、Step 5

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] `answer_keywords`、`own_episode_windows`、`cross_episode_hits` 的測試通過（含 STOPWORDS、同分取前、跳過本集、無 keyword 回 `[]`）
- [ ] CLI 產出 80 列 candidates.jsonl 和 evidence_draft.json 骨架；重跑不覆寫草稿
- [ ] `DTEST tests/` 全部通過；commit
