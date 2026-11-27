# 08b: 把第 1 步採用的 ASR 處理接進產品

**What to build:** 依 07 中使用者的採用決定，將被採用的處理（提示詞／hotwords、字典校正、LLM 校正之一或多個）接進產品的轉錄流程。若採用的處理需要集數標題等 metadata，依使用者決定的輸入方式設計。若決定是「都不採用」，此 ticket 標為 wontfix。

Source plan: `docs/superpowers/plans/2026-11-28-acqpod-asr-stage.md`（Task 8 中「Consumes: Task 7 的採用決定」）

**Blocked by:** 07, 08a

**Status:** superseded（spec 2026-11-28 改版為 27 集 speech RAG，由新計畫的 ticket 取代）

- [ ] 被採用的處理在產品轉錄流程中生效，有對應測試
- [ ] 全部測試在 Docker 中通過，smoke 全流程仍回答含 `1937`
- [ ] commit
