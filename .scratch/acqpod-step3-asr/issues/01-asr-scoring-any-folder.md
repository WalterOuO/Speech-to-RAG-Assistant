# 01: ASR 計分改成任意目錄、27 集

**What to build:** `score.py` 的計分改成 `score_dir(transcripts, regions, keywords)`，涵蓋 27 集，缺任何一集就報錯並列出缺的集數。`freeze_regions.py` 改成 `draft_regions(baseline)`，路徑改用參數。凍結檔的位置是 `eval/acqpod/frozen/asr_regions.json` 和 `answer_keywords.json`。

Source plan: Task 1；Review Focus 4

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] `test_score_dir_totals_over_episodes`、`test_score_dir_rejects_missing_episode`、`test_draft_regions_finds_30_word_gap` 通過
- [ ] `DTEST tests/` 全部通過；commit
