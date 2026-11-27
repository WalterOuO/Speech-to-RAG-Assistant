# 03: 後端英文化（embedding 與 prompt）

**What to build:** 配合英文的 acqpod 資料集，後端改為英文：
- Embedding 預設模型改為 `BAAI/bge-small-en-v1.5`（同為 384 維）。
- Prompt 將原有規則照原意翻成英文：只依據 context 回答、可整合多段、可整理但不加入外部知識、不說明推理、不加前言、只輸出答案；無法回答時固定回 `"The answer cannot be found in the documents."`；段落標題為 `Context:` / `Question:` / `Answer:`。
- 檢索不到資料時回 `"No relevant reference material was found in the documents."`。
- LLM 呼叫失敗時 HTTP 500 的 detail 為 `"Ollama call failed: <error>"`。

Streamlit 前端的中文介面**不改**。

Source spec: `docs/superpowers/specs/2026-11-27-qdrant-hybrid-baseline-design.md`

**Blocked by:** 02（同樣修改問答流程與其測試，排在後面避免衝突）

**Status:** ready-for-agent

- [ ] Embedding 預設為 `BAAI/bge-small-en-v1.5`
- [ ] Prompt 為英文且涵蓋上述所有規則與固定回覆句
- [ ] 找不到資料與 LLM 失敗的訊息為上述英文字串
- [ ] prompt 與 RAG service 測試的字串斷言更新為英文
- [ ] 前端未被修改
- [ ] 全部測試通過
