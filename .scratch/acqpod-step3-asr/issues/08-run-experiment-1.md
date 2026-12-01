# 08: 跑實驗 1：initial_prompt、hotwords 重新轉錄（GPU）

**What to build:** 釋放 GPU 後，用產品的轉錄函式分別以 `prompt`、`hotwords` 兩種給法重新轉錄 27 集（各約 50 分鐘，可以續跑）。再為 baseline 和這兩個變體計分。

Source plan: Task 8

**Blocked by:** 01, 02, 03（計分需要凍結的區段和關鍵詞）

**Status:** ready-for-agent（轉錄本身只依賴 GPU 空著，可以先跑；計分要等 02、03 凍結）

- [ ] 兩個變體各 27 個 `.txt` 和 `timing.json`
- [ ] `scores/baseline.json`、`prompt.json`、`hotwords.json`；commit
