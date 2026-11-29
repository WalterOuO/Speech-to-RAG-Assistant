# acqpod 第 4 步：retrieval 策略優化 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在產品的切段與檢索程式裡加入 5 個策略（①～⑤），每個都有設定開關；再用 V1～V4 四個變體跑 RAG、評分、比較，選出 retrieval_opt。

**Architecture:**
- 策略寫在 `app/`，由 `Settings` 的開關控制。預設值全部關閉，讓產品行為和現在完全相同，等結果出來再改預設值（Task 8）。
- 評估端用 `--variant` 把一組設定套到 `settings` 上，再呼叫同一套 `index_transcript` 和 `retrieve`（spec 第 4 節做法 A）。
- 比較工具 `compare` 加一條第 4 步的採用規則 `step4`。

**Tech Stack:** Python 3.11、langchain-qdrant 1.2.0 和 qdrant-client 1.15.1（混合檢索）、sentence-transformers 5.5.1（`CrossEncoder`）、Ollama `qwen3:8b`、第 3 步的 RAGAS 付費評分器 `eval.acqpod.judge.score_paid`、pytest、Docker（worker image）。

**Spec:** `docs/superpowers/specs/2026-11-28-acqpod-speech-rag-eval-design.md` 第 4 步。問題分析在 `docs/acqpod-experiment-findings.md` 的 retrieval_opt。

## Global Constraints

- 只試產品負擔得起的策略：上傳時不能每個 chunk 都呼叫 LLM，提問時不能多呼叫 LLM。
- 起點是 data_opt 的逐字稿。第 3 步還沒選出 data_opt 之前，Task 7 不開始。
- **採用規則**（spec 第 4 步，實驗前固定），兩點都要成立：
  1. CR 或 CP 的平均提升，而且另一個指標的平均下降不超過 **0.025**。
  2. AC 沒有顯著變差，也就是 95% 信賴區間上限不小於 0。
- 變體和比較對象：
  - V1 = ①②⑤，和 data_opt 比。
  - V2 = V1 + ④，和 V1 比。
  - V3 = V1 + ③，和 V1 比。
  - V4 = 全部，和 V2、V3 中較好的一個比。只有在 V3 比 V1 有提升時才做。
- 每個變體評四個指標，用付費 key（`score_paid`）。Faithfulness 只報告、不進規則。報告要寫出一共比較了幾組。
- 防止偷看答案：摘要和集名只能來自 ASR 逐字稿和檔名，不能來自參考稿或 `human_answer`。
- 評分器一次只跑一個（`eval/results/score.lock`）。qwen 和 ASR 輪流用 GPU。
- 每一則回覆、文件和報告都用繁體中文。git 只 add 該任務的路徑，commit 訊息結尾加 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`。
- 測試一律在 Docker 裡跑：`.\.superpowers\sdd\2026-11-28-acqpod-step1c-ragas\dtest.ps1 <log名> <pytest 路徑>`。

## 計畫裡做的決定（spec 留給實作者的部分）

- **① 加 ⑤ 的參數**：
  - 用句子邊界組成約 400 字元的小 chunk（`CHUNK_SIZE=400`），小 chunk 之間不重疊（`CHUNK_OVERLAP_SENTENCES=0`）。
  - 檢索時每個命中的小 chunk 前後各帶 1 段（`RAG_WINDOW=1`），所以交給 qwen 的每段約 1,200 字元，和現在的 1,000 字元相近。
  - ① 的「加大重疊」由 ⑤ 的前後段來實現：相鄰命中的視窗本來就會共用內容，不必再讓小 chunk 互相重疊。
  - 單一句子超過 `CHUNK_SIZE` 時（ASR 稿有很長、沒有標點的段落），在空白處硬切。
- **② 集名**：取自檔名。去掉副檔名，`_` 和 `-` 換成空白，例如 `nvidia_part_i_the_gpu_company_19932006.mp3` 變成 `nvidia part i the gpu company 19932006`。
- **開頭文字的格式**：`Episode: <集名>\n`。③ 開啟時再加一行 `Summary: <摘要>\n`。這段開頭文字會放進 `page_content`，所以會一起做 embedding 和 BM25，也會一起交給 qwen 和 judge。
- **③ 摘要**：
  - 逐字稿每 2,500 字切一段，每段請 qwen 寫一段摘要，再合併成一段 50 字以內的摘要。
  - 評估時用固定取樣（temperature 0、seed 42），並快取在 `eval/results/04-retrieval/summaries.json`，讓 V3、V4 用同一份摘要。
- **④ Reranker**：
  - 候選模型依序是 `BAAI/bge-reranker-base`、`cross-encoder/ms-marco-MiniLM-L-6-v2`，在 CPU 上跑。
  - 對 80 題各重排 20 個候選，**平均每題 ≤ 2.0 秒**就採用第一個符合的模型。
  - 重排的對象是小 chunk（含開頭文字），重排完才做 ⑤ 的視窗。
- **視窗重疊**：依名次處理命中的 chunk。同一集、而且視窗和已經收下的視窗重疊的，就跳過不收。一直收到 `k` 個視窗為止。所以向 Qdrant 要的候選數 `RAG_CANDIDATES=20`。
- **collection 和結果的位置**：
  - collection 名稱是 `acqpod_r4_<v>`，例如 `acqpod_r4_v1`。
  - RAG 結果放在 `eval/results/04-retrieval/rag/<v>/`。
  - 比較報告放在 `eval/results/04-retrieval/reports/<v>-vs-<對照>/`。
- **Groq 用量估計**：每個變體約 110 萬 tokens，4 個變體約 450 萬 tokens。

## Review Focus

1. **集數很短**，只有 1–2 個 chunk：視窗不能要求 id < 0 或超過最後一個 chunk 的段落，而且要照常回傳。→ Task 3 `test_window_clips_at_episode_edges`
2. **前幾名是同一集的相鄰 chunk**，例如 id 10 和 11：context 裡不能出現重複的文字。→ Task 3 `test_overlapping_windows_are_skipped`
3. **很長、沒有標點的 ASR 段落**：切出來的 chunk 仍然不能超過 `CHUNK_SIZE`。→ Task 1 `test_run_on_text_is_cut_at_whitespace`
4. **檔名有空白、括號或沒有副檔名**，例如 `My Show (ep 3).mp3`、`clip`：集名要可讀，不能出錯。→ Task 1 `test_episode_name_from_odd_filenames`
5. **靜音音檔**（空的逐字稿）：仍然回傳 0 個 chunk，③ 也不能呼叫 LLM。→ Task 2 `test_empty_transcript_never_calls_the_summarizer`

---

### Task 1: 句子切段（①）與集名開頭（②）

**Files:**
- Create: `app/services/chunking.py`
- Modify: `app/config.py`（加設定）、`app/tasks/speech_tasks.py:32-38`（`split_transcript`）、`eval/acqpod/asr/ad_cut.py`（改成從 app import `split_sentences`，刪掉自己的版本）
- Test: `tests/test_chunking.py`、`tests/test_services_speech.py`

**Interfaces:**
- Produces:
  - `app.config.Settings` 的新欄位，預設值都等於現在的行為：
    - `CHUNK_STRATEGY: str = "chars"`（可設 `"chars"` 或 `"sentences"`）
    - `CHUNK_OVERLAP_SENTENCES: int = 0`
    - `EPISODE_HEADER: bool = False`
    - `EPISODE_SUMMARY: bool = False`
    - `RAG_WINDOW: int = 0`
    - `RAG_CANDIDATES: int = 20`
    - `RERANK_MODEL: str = ""`
  - `chunking.split_sentences(text: str) -> list[str]`：從 `ad_cut` 搬過來，行為不變，`"".join()` 會還原原文。
  - `chunking.sentence_chunks(text: str, max_chars: int, overlap_sentences: int = 0) -> list[str]`
  - `chunking.episode_name(filename: str) -> str`
  - `chunking.build_header(filename: str, summary: str | None) -> str`
  - `speech_tasks.split_transcript(transcript: str, filename: str, summary: str | None = None) -> list[Document]`：`metadata` 包含 `source_audio`、`chunk_id`、`body`（不含開頭文字）、`header`。

- [ ] **Step 1: 寫失敗的測試**（`tests/test_chunking.py`）

```python
def test_sentence_chunks_end_at_sentence_ends():
    text = "One two three. Four five six. Seven eight nine. Ten."
    chunks = sentence_chunks(text, max_chars=30)
    assert chunks == ["One two three. Four five six. ", "Seven eight nine. Ten."]
    assert "".join(chunks) == text

def test_overlap_repeats_whole_sentences():
    chunks = sentence_chunks("A a. B b. C c. D d.", max_chars=10, overlap_sentences=1)
    assert chunks[1].startswith("B b.")

def test_run_on_text_is_cut_at_whitespace():
    text = " ".join(["word"] * 300)            # 1,499 chars, no sentence end
    chunks = sentence_chunks(text, max_chars=400)
    assert all(len(c) <= 400 for c in chunks) and "".join(chunks) == text

@pytest.mark.parametrize("filename, name", [
    ("nvidia_part_i_the_gpu_company_19932006.mp3", "nvidia part i the gpu company 19932006"),
    ("My Show (ep 3).mp3", "My Show (ep 3)"), ("clip", "clip"), ("a-b_c.m4a", "a b c")])
def test_episode_name_from_odd_filenames(filename, name):
    assert episode_name(filename) == name

def test_header_lines():
    assert build_header("costco.mp3", None) == "Episode: costco\n"
    assert build_header("costco.mp3", "Warehouse club history.") == \
        "Episode: costco\nSummary: Warehouse club history.\n"
```

在 `tests/test_services_speech.py` 加：

```python
def test_split_transcript_defaults_unchanged():       # chars, no header: same chunks as before
    docs = split_transcript("x " * 900, "a.mp3")
    assert [d.metadata["chunk_id"] for d in docs] == list(range(len(docs)))
    assert all(d.page_content == d.metadata["body"] and d.metadata["header"] == "" for d in docs)

def test_split_transcript_sentences_with_header(monkeypatch):
    monkeypatch.setattr(settings, "CHUNK_STRATEGY", "sentences")
    monkeypatch.setattr(settings, "CHUNK_SIZE", 30)
    monkeypatch.setattr(settings, "EPISODE_HEADER", True)
    docs = split_transcript("One two three. Four five six. Seven eight nine.", "costco.mp3")
    assert docs[0].page_content == "Episode: costco\nOne two three. Four five six. "
    assert docs[0].metadata["body"] == "One two three. Four five six. "
```

- [ ] **Step 2: 執行，確認失敗**

`dtest.ps1 t1 tests/test_chunking.py tests/test_services_speech.py`，預期 ImportError（`app.services.chunking` 不存在）。

- [ ] **Step 3: 實作**
  - `sentence_chunks`：把 `split_sentences` 的句子依序併入目前的 chunk，加入下一句會超過 `max_chars` 時就換新 chunk。單一句子超過 `max_chars` 時，在空白處切開。
  - `split_transcript`：依 `CHUNK_STRATEGY` 選字元切段或句子切段。header 在 `EPISODE_HEADER` 開啟時取 `build_header(filename, summary if settings.EPISODE_SUMMARY else None)`，否則是 `""`。`page_content = header + body`。
  - `ad_cut.py` 改成 `from app.services.chunking import split_sentences`。

- [ ] **Step 4: 執行，確認通過**

`dtest.ps1 t1 tests/test_chunking.py tests/test_services_speech.py tests/eval/test_asr_ad_cut.py`，預期全部 PASS。

- [ ] **Step 5: Commit**

`feat(app): sentence chunking and episode header behind settings flags`

### Task 2: 每集摘要（③）

**Files:**
- Create: `app/services/summary.py`
- Modify: `app/tasks/speech_tasks.py:41-47`（`index_transcript`）
- Test: `tests/test_summary.py`、`tests/test_services_speech.py`

**Interfaces:**
- Consumes: Task 1 的 `split_transcript(..., summary=...)`、`build_header`
- Produces:
  - `summary.SEGMENT_WORDS = 2500`、`summary.MAX_SUMMARY_WORDS = 50`
  - `summary.summarize_episode(transcript: str, llm: Callable[[str], str]) -> str`：每段呼叫一次 llm，最後再呼叫一次合併，並去掉 `<think>` 區塊。
  - `speech_tasks.index_transcript(transcript: str, filename: str, collection_name: str | None = None, summary: str | None = None) -> int`：`EPISODE_SUMMARY` 開啟而且 `summary` 是 None 時，用 `get_llm().invoke` 產生摘要。

- [ ] **Step 1: 寫失敗的測試**

```python
def test_one_call_per_segment_plus_one_merge():
    calls = []
    llm = lambda p: calls.append(p) or "<think>x</think>Short summary."
    out = summarize_episode(" ".join(["w"] * 6000), llm)        # 3 segments of <= 2500 words
    assert len(calls) == 4 and out == "Short summary."
    assert "50 words" in calls[-1]

def test_empty_transcript_never_calls_the_summarizer(monkeypatch):
    monkeypatch.setattr(settings, "EPISODE_SUMMARY", True)
    with patch("app.tasks.speech_tasks.get_llm") as gl, patch("app.tasks.speech_tasks.get_vector_store"):
        assert index_transcript("   ", "a.mp3") == 0
    gl.assert_not_called()

def test_given_summary_is_used_without_calling_the_llm(monkeypatch):
    monkeypatch.setattr(settings, "EPISODE_SUMMARY", True)
    monkeypatch.setattr(settings, "EPISODE_HEADER", True)
    with patch("app.tasks.speech_tasks.get_llm") as gl, patch("app.tasks.speech_tasks.get_vector_store") as gvs:
        index_transcript("Hello there.", "a.mp3", summary="S.")
    gl.assert_not_called()
    (docs,), _ = gvs.return_value.add_documents.call_args
    assert docs[0].page_content.startswith("Episode: a\nSummary: S.\n")
```

- [ ] **Step 2: 執行，確認失敗**

`dtest.ps1 t2 tests/test_summary.py tests/test_services_speech.py`，預期 ImportError。

- [ ] **Step 3: 實作**
  - 分段摘要的 prompt：「Summarize this part of a business podcast transcript in 3 sentences: the company, people and events discussed.」
  - 合併的 prompt：「Combine these partial summaries into one summary of at most 50 words naming the company and the main topics.」
  - prompt 只放逐字稿或部分摘要，不放其他資料。

- [ ] **Step 4: 執行，確認通過**，然後跑整個 `tests/`，預期全部 PASS。

- [ ] **Step 5: Commit**

`feat(app): per-episode summary header (contextual retrieval, light)`

### Task 3: 前後段視窗（⑤）

**Files:**
- Modify: `app/db/vector_store.py`（加 `fetch_chunks`）、`app/services/rag_service.py`
- Test: `tests/test_window.py`、`tests/test_vector_store.py`

**Interfaces:**
- Consumes: Task 1 的 metadata（`source_audio`、`chunk_id`、`body`、`header`）
- Produces:
  - `vector_store.fetch_chunks(collection_name: str | None, source_audio: str, chunk_ids: list[int]) -> dict[int, Document]`：用 `scroll`，filter 是 `metadata.source_audio` 等於來源，加上 `metadata.chunk_id` 屬於清單（`MatchAny`）。
  - `rag_service.expand_windows(hits: list[Document], k: int, window: int, fetch: Callable[[str, list[int]], dict[int, Document]]) -> list[Document]`
    - 回傳的 Document：`page_content = header + 視窗內各段的 body 依 id 串接`。
    - metadata 是命中段落的 metadata，再加上 `window: [lo, hi]`。

- [ ] **Step 1: 寫失敗的測試**（`tests/test_window.py`，用假的 `fetch` 取代 Qdrant）

```python
def _doc(src, i, header="Episode: e\n"):
    return Document(page_content=header + f"b{i} ", metadata={"source_audio": src, "chunk_id": i,
                                                             "body": f"b{i} ", "header": header})

STORE = {("e.mp3", i): _doc("e.mp3", i) for i in range(6)} | {("f.mp3", 0): _doc("f.mp3", 0)}
fetch = lambda src, ids: {i: STORE[(src, i)] for i in ids if (src, i) in STORE}

def test_window_joins_neighbours_once_with_one_header():
    [d] = expand_windows([_doc("e.mp3", 3)], k=1, window=1, fetch=fetch)
    assert d.page_content == "Episode: e\nb2 b3 b4 " and d.metadata["window"] == [2, 4]

def test_window_clips_at_episode_edges():
    [a, b] = expand_windows([_doc("e.mp3", 0), _doc("f.mp3", 0)], k=2, window=1, fetch=fetch)
    assert a.page_content == "Episode: e\nb0 b1 " and b.page_content == "Episode: e\nb0 "

def test_overlapping_windows_are_skipped():
    hits = [_doc("e.mp3", 3), _doc("e.mp3", 4), _doc("e.mp3", 0)]
    out = expand_windows(hits, k=2, window=1, fetch=fetch)
    assert [d.metadata["chunk_id"] for d in out] == [3, 0]
```

在 `tests/test_services_rag.py` 加：

```python
def test_retrieve_with_window_asks_for_candidates(monkeypatch):
    monkeypatch.setattr(settings, "RAG_WINDOW", 1)
    with patch("app.services.rag_service.get_vector_store") as gvs, \
         patch("app.services.rag_service.expand_windows", return_value=["w"]) as ew:
        assert rag_service.retrieve("q", collection_name="c") == ["w"]
    gvs.return_value.similarity_search.assert_called_once_with("q", k=20)
    assert ew.call_args.kwargs["k"] == 5 and ew.call_args.kwargs["window"] == 1
```

原本的 `test_retrieve_uses_top_k_and_named_collection` 不改，用來確認預設值下的行為完全不變。

- [ ] **Step 2: 執行，確認失敗**

`dtest.ps1 t3 tests/test_window.py tests/test_services_rag.py`

- [ ] **Step 3: 實作 `expand_windows` 和 `retrieve`**
  - 要向 Qdrant 要多少候選：`RERANK_MODEL` 或 `RAG_WINDOW` 有開時是 `RAG_CANDIDATES`，否則是 `k`。
  - `RAG_WINDOW > 0` 時回傳 `expand_windows(...)`，否則回傳 `hits[:k]`。
  - `fetch` 用 `functools.partial(fetch_chunks, collection_name)`。

- [ ] **Step 4: 執行，確認通過**，然後跑整個 `tests/`。

- [ ] **Step 5: Commit**

`feat(app): neighbour-window expansion of retrieved chunks`

### Task 4: Cross-Encoder Reranker（④）與延遲實測

**Files:**
- Create: `app/services/rerank.py`、`eval/acqpod/retrieval/__init__.py`、`eval/acqpod/retrieval/latency.py`
- Modify: `app/services/rag_service.py`（`retrieve` 在取得候選後、做視窗前重排）
- Test: `tests/test_rerank.py`、`tests/test_services_rag.py`

**Interfaces:**
- Produces:
  - `rerank.rerank(question: str, docs: list[Document], score: Callable[[list[tuple[str, str]]], list[float]]) -> list[Document]`：依分數由高到低排序。分數相同時保留原本的名次。
  - `rerank.get_scorer(model: str) -> Callable`：`lru_cache`，內部是 `CrossEncoder(model, device="cpu").predict`。
  - `eval.acqpod.retrieval.latency`：CLI `--collection C --model M`。對 80 題各取 20 個候選重排，印出並寫入 `eval/results/04-retrieval/latency_<模型簡名>.json`，內容是 `{"model", "mean_s", "p90_s", "n"}`。

- [ ] **Step 1: 寫失敗的測試**

```python
def test_rerank_orders_by_score_and_keeps_ties_stable():
    docs = [Document(page_content=t) for t in ("a", "b", "c")]
    out = rerank("q", docs, lambda pairs: [0.1, 0.9, 0.1])
    assert [d.page_content for d in out] == ["b", "a", "c"]

def test_retrieve_reranks_before_windowing(monkeypatch):
    monkeypatch.setattr(settings, "RERANK_MODEL", "m")
    with patch("app.services.rag_service.get_vector_store") as gvs, \
         patch("app.services.rag_service.get_scorer", return_value=lambda p: list(range(len(p)))):
        gvs.return_value.similarity_search.return_value = [Document(page_content=str(i)) for i in range(20)]
        out = rag_service.retrieve("q")
    assert [d.page_content for d in out] == ["19", "18", "17", "16", "15"]
```

- [ ] **Step 2: 執行，確認失敗**，然後實作，再執行確認通過。

- [ ] **Step 3: 實測延遲**
  - 在 `acqpod_r4_v1` 上執行：`.\eval\docker_eval.ps1 eval.acqpod.retrieval.latency --collection acqpod_r4_v1 --model BAAI/bge-reranker-base`。所以要等 Task 7 建好 V1 的索引後才做。
  - `mean_s ≤ 2.0` 就採用這個模型。否則改用 `cross-encoder/ms-marco-MiniLM-L-6-v2` 再量一次。兩個都超過時，停下來回報使用者。
  - 選定的模型和延遲寫進 findings 的 retrieval_opt。

- [ ] **Step 4: Commit**

`feat(app): CPU cross-encoder reranker; latency check`。如果已經量過延遲，把延遲結果的 json 一起 commit。

### Task 5: 變體設定與評估端串接

**Files:**
- Create: `eval/acqpod/retrieval/variants.py`
- Modify: `eval/acqpod/build_index.py`、`eval/acqpod/rag/run.py`
- Test: `tests/eval/test_retrieval_variants.py`、`tests/eval/test_rag_run.py`

**Interfaces:**
- Consumes: Task 1–4 的設定欄位；Task 2 的 `summarize_episode`、`index_transcript(..., summary=)`
- Produces:
  - `variants.VARIANTS: dict[str, dict]`：
    - `"v1"`：`CHUNK_STRATEGY="sentences"`、`CHUNK_SIZE=400`、`CHUNK_OVERLAP_SENTENCES=0`、`EPISODE_HEADER=True`、`RAG_WINDOW=1`
    - `"v2"`：v1 加上 `RERANK_MODEL=<Task 4 選定的模型>`
    - `"v3"`：v1 加上 `EPISODE_SUMMARY=True`
    - `"v4"`：v1 加上 v2 和 v3 的開關
  - `variants.apply_variant(name: str, settings) -> dict`：把設定寫到 `settings` 上，回傳寫入的值，好記進結果檔。名稱不存在時丟出 `KeyError`。
  - `variants.load_or_make_summaries(transcripts: dict[str, str], path: Path, llm) -> dict[str, str]`：已經快取的集數不重算，新算的立刻寫回 `path`。
  - `build_index --variant V`：套用設定。`EPISODE_SUMMARY` 開啟時，用 `load_or_make_summaries` 產生摘要（`get_llm(temperature=0, seed=42)`），再傳給 `index_transcript`。索引紀錄的 json 加上 `variant` 和 `settings`。
  - `rag.run --variant V`：套用同一組設定，`run.json` 加上 `variant` 和 `settings`。

- [ ] **Step 1: 寫失敗的測試**

```python
def test_apply_variant_sets_and_reports(monkeypatch):
    s = Settings()
    applied = apply_variant("v3", s)
    assert s.CHUNK_STRATEGY == "sentences" and s.EPISODE_SUMMARY and s.RAG_WINDOW == 1
    assert applied["CHUNK_SIZE"] == 400

def test_unknown_variant():
    with pytest.raises(KeyError):
        apply_variant("v9", Settings())

def test_summaries_are_cached(tmp_path):
    calls = []
    llm = lambda p: calls.append(p) or "S."
    load_or_make_summaries({"a": "x."}, tmp_path / "s.json", llm)
    n = len(calls)
    assert load_or_make_summaries({"a": "x.", "b": "y."}, tmp_path / "s.json", llm) == {"a": "S.", "b": "S."}
    assert len(calls) == 2 * n
```

- [ ] **Step 2: 執行，確認失敗**，然後實作，再跑整個 `tests/`，預期全部 PASS。

- [ ] **Step 3: Commit**

`feat(eval): retrieval variants v1-v4 wired into build_index and rag.run`

### Task 6: 第 4 步的採用規則

**Files:**
- Modify: `eval/acqpod/compare.py`
- Test: `tests/eval/test_compare.py`

**Interfaces:**
- Produces:
  - `compare.decide_step4(recall_diff: float, precision_diff: float, correctness: str | None) -> Decision`
  - `compare(..., rule="step4")`
  - CLI `--rule step4`，markdown 的依據寫「第 4 步採用規則（不要求顯著）」。

- [ ] **Step 1: 寫失敗的測試**

```python
@pytest.mark.parametrize("cr, cp, ac, action", [
    (+0.010, -0.025, "same", "adopt"),      # CR up, CP down exactly 0.025: allowed
    (+0.010, -0.026, "same", "keep"),       # CP down more than 0.025
    (-0.010, +0.030, "same", "adopt"),      # CP up, CR down 0.010
    (0.0, 0.0, "same", "keep"),             # nothing improved
    (+0.050, +0.050, "worse", "keep"),      # AC significantly worse
    (+0.050, 0.0, None, "needs_answers")])
def test_decide_step4(cr, cp, ac, action):
    assert decide_step4(cr, cp, ac).action == action
```

另外寫一個 CLI 測試 `test_compare_cli_step4_rule`：用兩組假的 `ragas.jsonl` 跑 `--rule step4`，確認 `comparison.json` 的 `rule_set == "step4"`。

- [ ] **Step 2: 執行，確認失敗**，然後實作，再執行確認通過。

  規則：

```text
improved = recall_diff > 0 or precision_diff > 0
ok = min(recall_diff, precision_diff) >= -0.025
correctness == "worse" -> keep; not (improved and ok) -> keep
correctness is None -> needs_answers; else adopt
```

- [ ] **Step 3: Commit**

`feat(eval): step 4 adoption rule (mean gain, 0.025 tolerance, AC guard)`

### Task 7: 跑 V1～V4、比較、記錄

**前提**：
- 使用者已經選定 data_opt，以及它的逐字稿資料夾 `<D>` 和 RAG 結果資料夾 `<DR>`。
- 組合實驗和實驗 4 都已經跑完。GPU 和評分器都空著，worker 是停的。

**Files:**
- Create: `eval/results/04-retrieval/README.md`
- 結果：`eval/results/04-retrieval/{summaries.json, latency_*.json, rag/<v>/, reports/*}`
- Modify: `docs/acqpod-experiment-findings.md`（retrieval_opt）

- [ ] **Step 1: V1。** 依序執行，前一步成功才跑下一步：
  1. `build_index --transcripts <D> --collection acqpod_r4_v1 --variant v1`
  2. `rag.run --collection acqpod_r4_v1 --variant v1 --out eval/results/04-retrieval/rag/v1`
  3. `judge.score_paid eval/results/04-retrieval/rag/v1 --metrics all`（結束碼 4 是拒答造成的 NaN，屬於正常）
  4. `compare <DR> eval/results/04-retrieval/rag/v1 --rule step4 --out eval/results/04-retrieval/reports/v1-vs-data_opt`
- [ ] **Step 2: Task 4 Step 3**：在 `acqpod_r4_v1` 上量 reranker 延遲，選定模型後填進 `VARIANTS["v2"]`，然後 commit。
- [ ] **Step 3: V2、V3。** 和 Step 1 相同的四個指令，比較對象是 `rag/v1`。
  - V3 的 `build_index` 會呼叫 qwen 產生摘要，每集約 10 多次呼叫。
- [ ] **Step 4: 判斷要不要做 V4。** 看 `reports/v3-vs-v1/comparison.json` 的 `decision.action`：
  - 是 `adopt`：跑 V4，比較對象是 V2、V3 中較好的一個。「較好」指 V2 和 V3 互相比較時，依 `step4` 規則被採用的那一個；兩個都沒被採用時，取 CR、CP 平均差總和較大的一個。
  - 不是 `adopt`：不做 V4，並在 README 寫明原因。
- [ ] **Step 5: 選出 retrieval_opt**：最後一個被採用的變體。連 V1 都沒有被採用的話，retrieval_opt 就等於 data_opt。
- [ ] **Step 6: 寫 `eval/results/04-retrieval/README.md`**：
  - 每個變體的設定，以及它的比較對象。
  - 四個指標的平均差和信賴區間。
  - 採用與否，以及依據哪一條。
  - 一共比較了幾組，並寫明「沒有要求顯著」。
  - reranker 的延遲、拒答題數的變化、Groq 用量（含 `cached_tokens`）。
- [ ] **Step 7: 更新 findings 的 retrieval_opt。** 只留最新的結論。
- [ ] **Step 8: Commit**

`feat(eval): step 4 retrieval variants scored and compared; retrieval_opt = <v>`

### Task 8: 產品預設值改成 retrieval_opt

**前提**：Task 7 完成，而且使用者確認要上產品。如果 retrieval_opt 用到 ④，要先問使用者：worker 和 web 的記憶體是否允許在 CPU 上載入 reranker 模型。

**Files:**
- Modify: `app/config.py`（預設值改成 retrieval_opt 的設定）、`.env.example`（如果有的話）
- Test: `tests/test_services_speech.py`、`tests/test_services_rag.py`

- [ ] **Step 1:** 把 `test_split_transcript_defaults_unchanged` 和 `test_retrieve_uses_top_k_and_named_collection` 改成斷言新的預設值，執行確認失敗。
- [ ] **Step 2:** 改預設值，然後跑整個 `tests/`，預期全部 PASS。
- [ ] **Step 3:** 更新 `docs/environment-reference.md` 的設定說明。
- [ ] **Step 4: Commit**

`feat(app): retrieval_opt as product defaults`。注意：預設值改了之後，已經上傳過的音檔要重建索引才會套用新的切段。
