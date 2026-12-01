# 01: 資料集模組擴充成 27 集，加上題目 id

**What to build:** 評估程式有一個共用的資料集模組，列出 27 個 QA 集數（字母排序，和 audio 資料夾的 27 個 mp3 一致），把 80 題讀成帶 `qid`（q01–q80，依 CSV 列序）的題目物件，GPT-4 兩組答案和標籤都對上欄位。原本只服務 ASR 的資料集模組被取代，ASR 的 glossary 防偷看檢查改用 27 集。

Source plan: `docs/superpowers/plans/2026-11-28-acqpod-step1-setup.md` Task 1

**Blocked by:** None (can start immediately)

**Status:** done

測試 seam（使用者 2026-11-28 選定）：只測 `EPISODES`。`load_questions`、`transcript_path`、`load_reference`、真實資料集一致性依 interface 實作，但沒有測試。

- [x] `EPISODES` 是 27 個排序好的名稱，含 qualcomm、visa、nvidia_part_i_the_gpu_company_19932006（有測試）
- [x] `load_questions` 用 Mac Roman 讀 CSV，qid 依列序編號，GPT-4 with/without 的答案和標籤欄位對應（2026-11-28 補上測試）
- [x] `transcript_path`、`load_reference`、`load_qa` 行為不變（已實作，未測；舊的 transcript_path 測試隨舊檔刪除）
- [ ] 真實資料集一致性測試：使用者未選此 seam，未寫
- [x] 舊的 ASR 資料集模組和其測試已刪除，四個 asr 模組改 import，glossary 文件字串改成 evaluated episodes
- [x] `DTEST tests/` 全部通過（59 passed）
- [x] commit `refactor(eval): 27-episode dataset module with question ids`
