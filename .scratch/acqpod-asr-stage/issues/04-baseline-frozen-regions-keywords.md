# 04: Baseline 轉錄、凍結排除區段與答案關鍵詞

**What to build:** 4 集完整音檔的 turbo baseline 轉錄與計分。由 baseline 找出的排除區段經使用者確認為廣告／片頭片尾後凍結；20 題的答案關鍵詞只從 `human_answer` 抽取，經使用者確認後凍結。計分 CLI 輸出逐集與合計（S+D+I 加總 ÷ ref_words 加總）的 WER、專有名詞、以及關鍵詞在原生逐字稿與 ASR 稿中的召回。

Source plan: `docs/superpowers/plans/2026-11-28-acqpod-asr-stage.md`（Task 4）

**Blocked by:** 03

**Status:** superseded（spec 2026-11-28 改版為 27 集 speech RAG，由新計畫的 ticket 取代）

- [ ] baseline 4 集轉錄與 timing 產生，合計 RTFx 約 90（± 30%）
- [ ] 排除區段審查表交使用者確認，確認後凍結（人工關卡）
- [ ] 答案關鍵詞草稿交使用者確認，確認後凍結（人工關卡）
- [ ] baseline scores 產生，Qualcomm WER 在 0.08–0.16
- [ ] commit
