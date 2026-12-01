# 08: 評估執行器和可續跑的 turbo 轉錄 CLI，轉錄 27 集

**What to build:** 有一個 PowerShell 執行器，能在 worker image 的一次性容器裡（可選 GPU）跑任何評估模組，接好 compose 網路、HF cache、Ollama 和評分包資料夾。ASR 轉錄 CLI 改用產品的 `transcribe`，支援 baseline / prompt / hotwords 三種變體，中斷後可續跑（跳過已有的集數、timing 合併）。用它產出 27 集 baseline 逐字稿和耗時。

Source plan: Task 5 的執行器、transcribe CLI、Step 5

**Blocked by:** 01, 06

**Status:** done

2026-11-28：27 集共 75.5 小時音檔，ASR 合計 49.5 分鐘，RTFx 82.1–95.5，峰值顯存 5335 MiB（整台裝置）。timing.json 在每集完成後就合併寫入，中斷最多損失一集。先用 60 秒片段試跑，並確認重跑會跳過已完成的集數。

- [x] `test_pending_episodes_skips_finished`（含 `force`）通過；續跑時 timing.json 合併有測試
- [x] `docker_eval.ps1 [-Gpu] <module> [args]` 可用，judge 資料夾不存在時會建立
- [x] 舊的 `run_gpu.sh` 已刪除
- [x] GPU 前先停 Ollama 和 worker；背景跑 baseline 27 集
- [x] 27 個 .txt 都非空，timing.json 27 筆，RTFx 約 80–95，audio_s 合計約 75.5 小時
- [x] `DTEST tests/` 全部通過（99 passed）；commit（逐字稿與 timing 一起）
