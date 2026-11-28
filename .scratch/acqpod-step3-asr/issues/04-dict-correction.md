# 04: 實驗 2：專有名詞字典校正

**What to build:** `dict_correct.py`：
- 小寫形不在已知字（173 集裡出現 ≥ 3 次的字），也不在詞表裡的單字（長度 ≥ 4），換成相似度最高、而且 ≥ 0.85 的詞表詞。
- 保留標點、講者標籤和大小寫風格。
- CLI 讀一個逐字稿目錄、寫出另一個，並附上 `changes.json`。
- 詞表和已知字只能來自 metadata 和 173 集（防偷看）。

Source plan: Task 4；Review Focus 3、5

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] `test_close_misspelling_replaced_by_glossary_term`、`test_known_words_are_never_replaced`、`test_below_threshold_left_alone`、`test_speaker_labels_and_punctuation_preserved` 通過
- [ ] commit
