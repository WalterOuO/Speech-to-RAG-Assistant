# 02: vector store 依 collection 名稱快取，get_llm 可設定取樣

**What to build:** 產品的 vector store 可以指定 collection 名稱取得（同名同物件、不同名各自建立 collection，`None` 代表設定裡的預設 collection），embeddings 和 sparse embeddings 各自只建一次。`get_llm` 可以帶 `temperature` / `seed`，只有給值時才傳給 Ollama，產品預設行為不變。這讓評估程式可以寫入自己的 collection、用固定取樣產生答案。

Source plan: Task 2 的 vector_store 部分

**Blocked by:** None (can start immediately)

**Status:** done

測試 seam（使用者 2026-11-28 選定）：只測 `get_vector_store(name)`。`get_llm` 的取樣參數已實作但沒有測試；已確認 image 裡的 `OllamaLLM` 有 `temperature`、`seed` 欄位。

- [x] `test_get_vector_store_is_cached_per_collection`（in-memory client、fake embeddings）通過
- [ ] `test_get_llm_passes_sampling_only_when_given`：使用者未選此 seam，未寫
- [x] import 時不連 Qdrant、不建模型（重物件仍在 getter 內延遲 import）
- [x] 既有呼叫端（上傳、提問）不需改動仍可運作；`DTEST tests/` 全部通過（61 passed）
- [x] commit
