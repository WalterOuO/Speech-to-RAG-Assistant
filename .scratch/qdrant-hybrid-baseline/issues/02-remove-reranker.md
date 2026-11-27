# 02: 移除 CrossEncoder reranker

**What to build:** 問答流程不再經過 rerank：hybrid 檢索直接取前 5 筆組成 context 送給 LLM。回傳格式（question / answer / sources）與錯誤處理不變。此時仍使用 Chroma + BM25 Ensemble，可單獨觀察「拿掉 rerank」的效果。

Source spec: `docs/superpowers/specs/2026-11-27-qdrant-hybrid-baseline-design.md`

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] hybrid retriever 最終回傳 5 筆（BM25 與 dense 兩路各自的 k 調整為讓 Ensemble 結果截為 5 筆，或於 ask_question 截取前 5 筆）
- [ ] 刪除 `rerank_documents`、CrossEncoder 模型載入、`get_reranker`、`RERANKER_MODEL` 設定
- [ ] 測試移除 reranker fake / fixture 與 rerank 相關測試；ask_question 測試不再 patch rerank
- [ ] README 中描述 CrossEncoder rerank 的段落（架構圖、流程說明、技術表）更新為無 rerank
- [ ] 全部測試通過
