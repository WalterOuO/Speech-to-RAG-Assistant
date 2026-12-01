# 21: 🧑 人工關卡：judge 驗證迴圈，凍結 judge_prompt

**What to build:** 使用者在全新的 Claude Code session 裡評分 v1 包；讀回計分後，過門檻就把 `judge_prompt` 寫進 frozen config。沒過就從不一致項目找系統性問題改寫成下一版 prompt 再評，最多到 v3；v3 仍未過就停下回報，不降低門檻。README 記錄每版數字、PARTIAL 的處理、以及「對資料集標籤的一致率、prompt 在同一批上調所以略偏樂觀」。

Source plan: Task 11 Step 4–8

**Blocked by:** 14, 20

**Status:** **廢除**（spec RAGAS 修訂，2026-11-28）：不做 judge 驗證

- [ ] 告訴使用者開新 session 的指令後停下
- [ ] 讀回；有缺漏就補評包，有 JudgeOutputError 就交給使用者
- [ ] 每版 agreement_<version>.json 和 README 一列
- [ ] 通過時 config.json 有 `judge_prompt`；v3 未過時停下回報
- [ ] commit `feat(eval): validate the blind judge on the GPT-4 answers, freeze judge prompt`
