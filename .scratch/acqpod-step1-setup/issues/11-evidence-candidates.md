# 11: 證據候選產生器

**What to build:** 對每題，從本集參考稿找出最相關的 3 句窗（依 question∪answer 非停用詞命中種類數排序），並在其他集數找出含全部答案關鍵字（數字或大寫開頭的 token）的段落。CLI 產出 80 列候選和一份證據草稿骨架（已存在時拒絕覆寫），供下一張票草擬證據。

Source plan: Task 7 的 candidates.py、Step 5

**Blocked by:** 01

**Status:** done → **廢除**（spec RAGAS 修訂，2026-11-28）：candidates 不再使用，程式和結果會刪除

跨集搜尋只在 27 集內（索引裡只有這 27 集，其他集數的段落不可能被檢索到）。80 題中 43 題沒有跨集命中（答案沒有數字或大寫詞，或其他集數沒有同時含全部關鍵字的段落）。

- [x] `answer_keywords`、`own_episode_windows`、`cross_episode_hits` 的測試通過（含 STOPWORDS、同分取前、跳過本集、無 keyword 回 `[]`）
- [x] CLI 產出 80 列 candidates.jsonl 和 evidence_draft.json 骨架；重跑不覆寫草稿（有測試）
- [x] `DTEST tests/` 全部通過（87 passed）；commit
