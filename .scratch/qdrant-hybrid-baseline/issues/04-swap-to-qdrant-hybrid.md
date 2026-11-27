# 04: 向量庫從 Chroma 換成 Qdrant hybrid

**What to build:** 向量庫改為 Qdrant server，hybrid search 由 Qdrant 原生執行（dense + BM25 sparse，RRF 融合），透過 langchain-qdrant 的 `QdrantVectorStore`（`RetrievalMode.HYBRID`，sparse 為 `FastEmbedSparse("Qdrant/bm25")`）。使用者可 `docker compose up`、上傳音檔、待轉錄完成後提問，取得帶 sources 的回答；重複上傳同一音檔仍回 "Audio already uploaded and indexed."。

設計重點：
- 新的向量庫模組（不要命名為 `qdrant_client`，避免和套件同名）負責建立 Qdrant client；collection 不存在時建立 named dense vector `"dense"`（embedding 維度、cosine）與 sparse vector `"sparse"`（`modifier=IDF`，BM25 必需）。
- 對外提供 `get_vector_store()`、`get_llm()`、`has_source_audio(filename)`（以 payload `metadata.source_audio` filter 計數/scroll）。
- 問答的 hybrid retriever 為 `vector_store.as_retriever(search_kwargs={"k": 5})`，不再使用記憶體 BM25 / EnsembleRetriever。
- Qdrant 必須用 server 模式（web 與 worker 兩個 process 同時存取）。

Source spec: `docs/superpowers/specs/2026-11-27-qdrant-hybrid-baseline-design.md`

**Blocked by:** 01、02

**Status:** done

- [x] 新向量庫模組以 Qdrant 實作上述三個函式，舊 Chroma 模組刪除
- [x] RAG service、speech service、speech task 改接新模組；speech task 寫入方式（`add_documents`）不變
- [x] Config 新增 `QDRANT_URL`（預設 `http://localhost:6333`）與 `QDRANT_COLLECTION`（預設 `speech_rag_collection`）
- [x] 依賴移除 `chromadb`、`langchain-chroma`（以及無人使用的 `rank-bm25`、`langchain-classic`），新增 `langchain-qdrant`、`qdrant-client`、`fastembed` 並 pin 版本
- [x] docker-compose 新增 `qdrant` 服務（`qdrant/qdrant`、port 6333、named volume）；web/worker 設 `QDRANT_URL=http://qdrant:6333` 並 depends_on qdrant；移除 chroma mount；FastEmbed 模型快取放在已掛載的 HF cache volume
- [x] 刪除 `chroma_langchain_db/`，`.gitignore` / `.dockerignore` 移除 chroma 條目
- [x] 測試的 fake 模組改為新向量庫模組；新增「retriever 以 k=5 建立」測試
- [x] README、HANDOFF、環境設定文件改為 Qdrant + hybrid（含本地開發需自行啟動 Qdrant container）
- [x] 全部測試通過


End-to-end check (2026-11-27, docker compose): web/worker wait for healthy Qdrant; upload → Whisper → Qdrant point with dense(384) + sparse vectors and metadata.source_audio; /rag/ask returned answer with sources; re-upload returned 'Audio already uploaded and indexed.' Found and fixed a startup race (web and worker both creating the collection → 409).
