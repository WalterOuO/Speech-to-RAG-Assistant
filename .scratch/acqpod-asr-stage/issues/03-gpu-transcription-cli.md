# 03: GPU 轉錄 CLI（baseline / prompt / hotwords 變體）

**What to build:** 一支在 `rag-demo-worker` 一次性 GPU 容器內執行的轉錄 CLI，用固定的 turbo 設定轉錄指定集數，輸出每集文字與 timing（音長、ASR 秒數、RTFx、峰值 VRAM）。prompt / hotwords 變體使用由 metadata 與「4 集以外」逐字稿建立的 glossary，glossary 建構時若收到評估集數的逐字稿會直接拒絕（防止偷看答案）。

Source plan: `docs/superpowers/plans/2026-11-28-acqpod-asr-stage.md`（Task 3）

**Blocked by:** 02

**Status:** ready-for-agent

- [ ] glossary 與 prompt 的測試通過，評估集數作為來源時丟 ValueError
- [ ] smoke 片段轉錄結果含 `1937` 與 `Paris`，RTFx > 20
- [ ] 模型載入時間不計入 ASR 秒數
- [ ] commit
