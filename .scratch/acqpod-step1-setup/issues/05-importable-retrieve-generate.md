# 05: 檢索和生成拆成可 import 的函式

**What to build:** 評估程式可以直接呼叫產品的檢索（指定 k 和 collection，排序和現在的 hybrid 檢索相同）和生成（給文件和可選的 llm，prompt 含 `[Chunk N]` 和文件內容）。`ask_question` 的回傳格式、沒有文件時的訊息、HTTP 500 行為都不變。import 時不連 Qdrant、不建 LLM。

Source plan: Task 3

**Blocked by:** 02

**Status:** done

- [x] `retrieve` 呼叫 `get_vector_store(collection_name).similarity_search(q, k=k or RAG_TOP_K)`，有測試
- [x] `generate` 的 prompt 含 chunk id、文件文字、問題，有測試；例外照原樣拋出
- [x] 三個既有 `ask_question` 測試改 patch `retrieve` / `get_llm` 後通過；`build_hybrid_retriever` 已移除
- [x] `DTEST tests/` 全部通過（70 passed，與 04 的工作區一起跑）
- [x] commit `refactor(rag): importable retrieve/generate with collection and llm parameters`
