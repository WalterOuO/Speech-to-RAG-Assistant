# 06: worker 上 GPU 且 concurrency 1、重建 image、真實 GPU 轉錄驗證

**What to build:** worker 容器拿到 GPU、記憶體上限 6G、一次只跑一個任務（兩個音檔同時上傳不會同時佔 GPU）。重建後的 image 能在真實 GPU 上用 turbo 轉錄：qualcomm 60 秒片段轉出正確內容，10 秒靜音檔轉出空字串。

Source plan: Task 4 Step 1–6；Review Focus 5、Review Focus 3（真實靜音檔）

**Blocked by:** 04

**Status:** done

image 重建於 2026-11-28 09:37（13.9 GB）。一次性容器會印一行 onnxruntime 的 `GetGpuDevices ... /sys/class/drm/card0` 警告，是 fastembed 的 onnxruntime 探測 GPU，不影響轉錄。

- [x] `test_compose_worker_runs_one_task_with_gpu` 先失敗後通過
- [x] `docker compose -p rag-demo up -d --build redis qdrant web worker` 成功，image 建立時間是剛剛，四個服務 Up
- [x] GPU 轉錄前先 `ollama stop qwen3:8b`、停 worker
- [x] 一次性 `--gpus all` 容器：qualcomm_60s 輸出含 `1937` 和 `Paris`；silence_10s.wav 輸出 `''`
- [x] `DTEST tests/` 全部通過（92 passed，新 image）
- [x] commit（compose 與測試；環境文件留給 07）
