# 08a: 產品 ASR 換成 faster-whisper turbo（GPU）

**What to build:** 上傳音檔後，worker 以 faster-whisper large-v3-turbo（CUDA、float16、batch 16、英文）轉錄，模型參數可由設定覆寫。沒有任何語音的音檔轉錄為空字串，任務仍標為 completed 且不寫入任何 chunk。Docker 設定讓 worker 使用 GPU，重建 image 時不帶入評估資料集。

Source plan: `docs/superpowers/plans/2026-11-28-acqpod-asr-stage.md`（Task 8，不含接入 Task 7 採用的處理；含 Review Focus 4、5）

**Blocked by:** 01

**Status:** superseded（spec 2026-11-28 改版為 27 集 speech RAG，由新計畫的 ticket 取代）

- [ ] 測試改用假的 faster_whisper 模組；模型依設定建立、轉錄段落 strip 後以空白串接、靜音音檔不崩潰
- [ ] 全部測試在 Docker 中通過
- [ ] image 重建成功，build context < 50 MB
- [ ] smoke 全流程：上傳 qualcomm_60s → completed → 提問回答含 `1937`；worker log 顯示 CUDA
- [ ] 環境參考文件的 GPU in Docker 一節已更新
- [ ] commit
