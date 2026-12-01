# Qdrant Hybrid Baseline (移除 Reranker、Chroma → Qdrant)

## 目的與原因
留下一個乾淨的 Naive RAG baseline，作為接下來 acqpod 資料集 RAG evaluation 與 ASR 驗證的比較基準。
檢索只用 Qdrant 原生 hybrid search（dense + BM25 sparse，RRF 融合），不再有 CrossEncoder rerank。

## Goals / Non-goals
- Goals：移除 reranker；向量庫換成 Qdrant server；hybrid 改由 Qdrant 執行；embedding 與 prompt 改為英文（配合英文的 acqpod 資料集）；所有受影響的程式、測試、docker-compose、依賴、文件同步更新；測試全綠。
- Non-goals（留給下一個 eval 專案）：文字直接灌入的 ingestion 路徑、eval 腳本、Chroma 資料搬移（目前為空）、Streamlit 前端 UI 文字翻譯。
- Anti-goals：baseline 混入額外的檢索技巧（rerank、query rewrite 等），或 Qdrant 細節滲進 service 層。

## Approaches
- **A. langchain-qdrant `QdrantVectorStore`，`RetrievalMode.HYBRID` + `FastEmbedSparse("Qdrant/bm25")`** — 程式最少、最標準，融合參數可調性較低。**← 選用**（baseline 越標準越好解讀；之後需要細調再換 B）
- B. 直接用 `qdrant-client` Query API（prefetch + fusion）— 控制力高，但需自寫寫入/建 collection/sparse 編碼，離開 LangChain 介面。
- （已排除）Qdrant dense + 記憶體 BM25 + EnsembleRetriever：不是 Qdrant 版 hybrid。

## 設計
1. **`app/db/chroma_client.py` → `app/db/vector_store.py`**（不叫 `qdrant_client.py`，避免和套件名混淆）
   - 建 `QdrantClient(url=settings.QDRANT_URL)`。
   - collection 不存在時建立：named dense vector `"dense"`（size = embedding 維度，cosine）＋ sparse vector `"sparse"`（`modifier=IDF`，BM25 必需）。
   - `QdrantVectorStore(client, collection_name, embedding, sparse_embedding=FastEmbedSparse("Qdrant/bm25"), retrieval_mode=HYBRID, vector_name="dense", sparse_vector_name="sparse")`。
   - 對外：`get_vector_store()`、`get_llm()`、`has_source_audio(filename) -> bool`（用 count/scroll + filter `metadata.source_audio`）。刪除 `get_reranker`。
2. **`rag_service.py`**：刪除 `rerank_documents`、`reranker`、BM25/Ensemble import 與無用 import；`build_hybrid_retriever()` 保留名稱，改為回傳 `vector_store.as_retriever(search_kwargs={"k": 5})`；`ask_question` 直接用 hybrid 結果組 context，sources 格式與錯誤處理流程不變。後端回給使用者的字串改英文：找不到時回 `"No relevant reference material was found in the documents."`，LLM 失敗時 detail 為 `"Ollama call failed: ..."`。
   - **`prompt.py`**：同一份規則（只依據 context、可整合多段、不加外部知識、不說明推理、只輸出答案）翻成英文；無法回答時固定回 `"The answer cannot be found in the documents."`；段落標題改為 `Context:` / `Question:` / `Answer:`。`test_prompt.py` 跟著改斷言。
3. **`speech_tasks.py`**：改 import 來源；`add_documents(chunks)` 用法不變。
4. **`speech_service.py`**：重複上傳檢查從 Chroma `vector_store.get(where=...)` 改成 `has_source_audio(filename)`。
5. **`config.py`**：`EMBEDDING_MODEL` 預設改為 `BAAI/bge-small-en-v1.5`（同為 384 維）；刪 `RERANKER_MODEL`；加 `QDRANT_URL`（預設 `http://localhost:6333`）、`QDRANT_COLLECTION`（預設 `speech_rag_collection`）。
6. **docker-compose**：新增 `qdrant` 服務（`qdrant/qdrant`，port 6333，named volume `qdrant_data`）；web/worker 加 `QDRANT_URL=http://qdrant:6333`、`depends_on: qdrant`；移除 `chroma_langchain_db` mount。
7. **依賴**：移除 `chromadb`、`langchain-chroma`；新增 `langchain-qdrant`、`qdrant-client`、`fastembed`（實際安裝後 pin 版本）。`sentence-transformers` 保留（HuggingFaceEmbeddings 需要）。`rank-bm25`、`langchain-classic` 若無其他使用者則移除。
8. **測試**：`conftest.py` mock 改為 `app.db.vector_store`（含 `has_source_audio`），刪 reranker fake/fixture；`test_services_rag.py` 刪 rerank 測試、移除 `rerank_documents` patch，新增「retriever 以 k=5 建立」測試；`test_services_speech.py` 改 patch `has_source_audio`；`test_tasks.py` 視需要調整。
9. **清理與文件**：刪 `chroma_langchain_db/`，`.gitignore`/`.dockerignore` 移除 chroma 條目；README、HANDOFF、`docs/environment-reference.md` 改寫為 Qdrant + hybrid、無 rerank。

## 我的判斷（可推翻）
- 送進 LLM 的筆數 = 5（同原 rerank 後數量）。
- Embedding 選 `bge-small-en-v1.5`：同家族、同維度、和原本一樣輕量，baseline 的變因最少。
- 英文化範圍只包含後端（prompt、回應字串、錯誤訊息）；Streamlit 前端的中文 UI 不動。
- Qdrant 用 server 模式（web 與 worker 兩個 process 同時存取，embedded 模式會鎖檔）。
- 本地非 Docker 開發需自行 `docker run qdrant/qdrant -p 6333:6333`，寫入 environment-reference。

## 留給實作者
- FastEmbed 模型快取位置（建議指到已掛載的 `hf_cache` volume，避免每次重下載）。
- 依賴的確切版本與相容性。
- Qdrant 容器記憶體上限。
