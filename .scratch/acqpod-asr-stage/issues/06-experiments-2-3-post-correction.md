# 06: 實驗 2（專有名詞字典校正）與實驗 3（LLM 校正）

**What to build:** 對 baseline 轉錄稿做兩種後處理並計分：(a) 以 glossary 做近似字比對校正首字母大寫的字；(b) 以 Ollama qwen3:8b 逐段校正專有名詞拼字，字數變化超過 5% 的段落退回原文，並記錄每集退回段落數。

Source plan: `docs/superpowers/plans/2026-11-28-acqpod-asr-stage.md`（Task 6，含 Review Focus 3）

**Blocked by:** 04（與 05 無程式相依，但 GPU 共用，依序執行）

**Status:** superseded（spec 2026-11-28 改版為 27 集 speech RAG，由新計畫的 ticket 取代）

- [ ] 字典校正與 LLM 校正的測試通過（含長度變化退回原文）
- [ ] glossary_fix、llm_fix 各有 4 集文字與 scores；llm_fix 另有 fallbacks 記錄
- [ ] commit
