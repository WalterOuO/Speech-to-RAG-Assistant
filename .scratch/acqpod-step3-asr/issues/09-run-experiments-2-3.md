# 09: 跑實驗 2、3

**What to build:** 對 baseline 稿分別做字典校正和 qwen3:8b 校正（後者用 GPU，預計數小時，可以續跑），再計分。

Source plan: Task 9

**Blocked by:** 04, 05（程式）；01, 02, 03（計分）；08 的 GPU 轉錄（實驗 3 不能和 ASR 同時用顯卡）

**Status:** ready-for-agent

- [ ] `transcripts/dict`、`transcripts/llm`，以及 `changes.json`、`stats.json`
- [ ] `scores/dict.json`、`scores/llm.json`；commit
