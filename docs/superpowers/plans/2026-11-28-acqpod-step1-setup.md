# acqpod 第 1 步（1a–1c）：產品 ASR 換 turbo、baseline 索引、評估指標與把關 Implementation Plan

> **部分取代（2026-11-28）**：spec 改成 RAGAS 評估（commit `38abf65`）。這份計畫裡 1a、1b 已完成的部分仍是紀錄；證據標註、命中判定、judge 評分包與驗證、McNemar、3 次穩定性檢查都已廢除，不要照做。1c 的新做法另寫新計畫，各票的處置見 `.scratch/acqpod-step1-setup/issues/` 的 Status 行。

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 產品 ASR 換成 GPU 上的 faster-whisper turbo 並拆成「轉錄」「寫入」兩個函式；用它轉錄 27 集、建 baseline collection；做好 retrieval 指標（證據標註、命中判定）、judge 評分流程與驗證、統計檢定，並凍結題目排除名單。

**Architecture:** 產品端只改 `app/`（轉錄、切段寫入、檢索、生成各成一個可 import 的函式，重物件延遲載入）。評估程式放 `eval/acqpod/`，直接 import 產品函式（spec 第 4 節做法 A），在 `rag-demo-worker` image 的一次性容器裡跑，透過 compose 網路連 Qdrant、透過 `host.docker.internal` 連 host 的 Ollama。凍結的評估輸入放 `eval/acqpod/frozen/`，結果放 `eval/results/01-setup/`。

**Tech Stack:** Python 3.11、faster-whisper 1.2.1（CTranslate2 + CUDA 12 cuBLAS/cuDNN wheels）、langchain-qdrant / Qdrant 1.15、Ollama `qwen3:8b`、jiwer、numpy、pytest、Docker（`--gpus all`）。

**Spec:** `docs/superpowers/specs/2026-11-28-acqpod-speech-rag-eval-design.md`（第 1 步的 1a、1b、1c，以及 5.1–5.4）。統計說明：`docs/evaluation-statistics.md`。環境：`docs/environment-reference.md`。

**範圍:** 只做 1a–1c（含 5.3 題目把關、5.4 judge 驗證、5.2 的統計工具）。1d（剩餘模型選型）開始前要先和使用者確認候選名單，另寫計畫；第 2 步以後也另寫。

## Global Constraints

- **所有測試和腳本都在 Docker 裡跑**（SAC 擋本機 Python）。測試指令，以下簡稱 `DTEST <path>`：
  `docker run --rm -v "${PWD}:/src" -w /src --entrypoint bash rag-demo-worker -c "pip install -q pytest -r eval/requirements.txt; python -m pytest <path> -p no:cacheprovider"`
- **在 worktree 裡用 compose 一律加 `-p rag-demo`**。不加的話專案名會變成資料夾名 `speech-rag-start-plan`，會建出新的空 volume，固定的 `container_name` 也會衝突。重建後的 `rag-demo-worker` image 帶的是本分支的依賴，main checkout 的舊程式（import `whisper`）在 merge 前不能用它跑。
- 評估腳本一律用 `eval/docker_eval.ps1`（Task 5 建立）執行。它接上 `rag-demo_default` 網路、`rag-demo_hf_cache` volume，以及評分包資料夾 `$env:USERPROFILE\acqpod-judge`。
- **GPU 一次只跑一件事**：
  - GPU 轉錄之前，先跑 `ollama stop qwen3:8b`，再跑 `docker compose -p rag-demo stop worker`（worker 第一次轉錄後會一直佔著約 5.3 GB 顯存）。
  - 用 Ollama 產生答案之前，確認沒有 ASR 在跑。
- turbo 設定：`WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")` 加 `BatchedInferencePipeline`，`batch_size=16`、`language="en"`。
- 編碼：QA CSV 用 `encoding="mac_roman"`，metadata 和逐字稿用 UTF-8。
- 正規化一律用 `eval/acqpod/asr/metrics.py` 的 `tokens()`（ASR 計分和命中判定共用），不用 Whisper 的 `EnglishTextNormalizer`。
- 評估產生答案時：`temperature=0.0`、`seed=42`。產品的 `get_llm()` 預設不變。
- **Judge 是使用者另開的全新 Claude Code session**：
  - 絕不呼叫 Anthropic API，也不在實驗 session 裡評分。
  - 評分包放 repo 外 `C:\Users\User\acqpod-judge\<pack_id>\`，最多 200 筆。
  - 待評檔只帶匿名 id、`question`、`human_answer`、`answer`。
- Judge 驗證門檻（實驗前固定）：整體一致率 ≥ 0.80、Cohen's kappa ≥ 0.6、CORRECT 和 INCORRECT 兩類各自一致率 ≥ 0.70。評分 prompt 最多 3 版。**資料集標籤是 `PARTIAL` 的 8 個答案照樣放進評分包，但不計入三個門檻**（使用者 2026-11-28 決定），它們的判定另外列出。
- 統計：二元指標用雙尾 exact McNemar，連續指標用成對 bootstrap 重抽 10,000 次報 95% CI，顯著水準 0.05。
- 5.3 不穩定門檻：超過 8 題不穩定時，之後的評分改成每個答案評 3 次取多數決。
- 結果格式（5.1）：每次跑產出逐題 JSONL、摘要 JSON、摘要 Markdown 表。
- git：commit 到 `speech-rag-start-plan`，只 `git add` 該 task 列出的路徑。**不要** add `.agents/`、`.vscode/`、`CLAUDE.md`、`docs/agents/`、`skills-lock.json`、`eval/datasets/` 底下的資料。commit 訊息結尾加 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`。
- 回覆使用者用繁體中文。

## Review Focus

1. **評估讀到不存在或空的 collection**：名稱打錯或 Qdrant volume 被重設時，`ensure_collection` 會悄悄建出空 collection，80 題全部變成沒命中。應該直接報錯。→ Task 9 `test_require_collection_rejects_missing_and_empty`。
2. **使用者改過的證據文字不再是原文，或在逐字稿裡出現兩次以上**：凍結時要報錯並指出題號，不能存錯的起訖位置。→ Task 7 `test_freeze_rejects_text_not_found_or_repeated`。
3. **音檔沒有任何語音**：轉錄結果是空字串，任務標為 completed，不寫入任何 chunk。→ Task 2 `test_process_audio_task_handles_silent_audio`，加上 Task 4 對真實靜音檔的檢查。
4. **Judge 輸出不合格**：空行、小寫判定、重複 id、未知 id、非 JSON 行、缺漏 id。空行忽略，小寫判定接受；其餘都要報錯或列為缺漏，不能默默計分。→ Task 10 `test_readback_*`。
5. **兩個音檔同時上傳**：threads pool 會讓兩個轉錄同時在 GPU 上跑，可能 OOM。worker 要一次只跑一個任務。→ Task 4 `test_compose_worker_runs_one_task_with_gpu`。

---

### Task 1: 資料集模組擴充成 27 集，加上題目 id

**Files:**
- Create: `eval/acqpod/dataset.py`（取代 `eval/acqpod/asr/dataset.py`）
- Delete: `eval/acqpod/asr/dataset.py`、`tests/eval/test_asr_dataset.py`
- Modify: `eval/acqpod/asr/glossary.py`、`eval/acqpod/asr/score.py`、`eval/acqpod/asr/freeze_regions.py`、`eval/acqpod/asr/transcribe.py`（只改 import 和 `ASR_EPISODES` → `EPISODES`）
- Test: `tests/eval/test_dataset.py`

**Interfaces:**
- Produces:
  - `EPISODES: tuple[str, ...]`：27 個 QA `file_name`，照字母排序，就是 `eval/datasets/acqpod/audio/` 的 27 個檔名去掉 `.mp3`。
  - `DATA_ROOT = Path("eval/datasets/acqpod")`。
  - `load_qa(path: Path) -> list[dict[str, str]]`：Mac Roman，行為不變。
  - `@dataclass(frozen=True) class Question`，欄位：`qid: str`、`question`、`human_answer`、`file_name`、`gpt4_with`、`gpt4_with_label`、`gpt4_without`、`gpt4_without_label`。
  - `load_questions(root: Path = DATA_ROOT) -> list[Question]`：`qid` 依 CSV 列序編為 `"q01"`…`"q80"`。
  - `transcript_path(root: Path, name: str) -> Path`：行為不變。
  - `load_reference(root: Path, name: str) -> str`。
- glossary 的防偷看檢查改用 `EPISODES`，所以專有名詞清單只從 27 集以外的 173 集建（spec 第 3 步）。

- [ ] **Step 1: 寫失敗的測試** `tests/eval/test_dataset.py`

```python
def test_episodes_are_the_27_qa_episodes_sorted():
    assert len(EPISODES) == 27 and list(EPISODES) == sorted(EPISODES)
    assert {"qualcomm", "visa", "nvidia_part_i_the_gpu_company_19932006"} <= set(EPISODES)

def test_load_questions_numbers_rows_and_maps_gpt4_columns(tmp_path):
    p = tmp_path / "acquired-qa-evaluation.csv"
    header = ("question,human_answer,ai_answer_without_the_transcript,ai_answer_without_transcript_correctness,"
              "ai_answer_with_the_transcript,ai_answer_with_the_transcript_correctness,"
              "quality_rating_for_answer_with_transcript,post_url,file_name\n")
    p.write_bytes((header + "Q1,Fr\x8fres,w1,INCORRECT,t1,CORRECT,5,u,qualcomm\n"
                   "Q2,A2,w2,PARTIAL,t2,INCORRECT,3,u,visa\n").encode("latin-1"))
    qs = load_questions(tmp_path)
    assert [q.qid for q in qs] == ["q01", "q02"]
    assert qs[0].human_answer == "Frères" and qs[0].gpt4_with_label == "CORRECT"
    assert qs[1].gpt4_without == "w2" and qs[1].gpt4_without_label == "PARTIAL"

def test_transcript_path_points_into_the_nested_folder():
    assert transcript_path(Path("root"), "qualcomm") == Path(
        "root/acquired-individual-transcripts/acquired-individual-transcripts/qualcomm.txt")

@pytest.mark.skipif(not (DATA_ROOT / "acquired-qa-evaluation.csv").exists(), reason="dataset not present (CI)")
def test_real_dataset_matches_episodes():
    qs = load_questions()
    assert len(qs) == 80 and {q.file_name for q in qs} == set(EPISODES)
```

- [ ] **Step 2: 確認測試失敗**：跑 `DTEST tests/eval/test_dataset.py`，預期 `ModuleNotFoundError: eval.acqpod.dataset`。
- [ ] **Step 3: 實作 `eval/acqpod/dataset.py`，並修改四個 `asr/*` 模組的 import**。`EPISODES` 直接寫死 27 個名稱的 tuple。`glossary.py` 的錯誤訊息改成 "evaluated episodes"。
- [ ] **Step 4: 跑全部測試確認通過**：`DTEST tests/`，預期全部 passed。
- [ ] **Step 5: Commit**：`git add eval/acqpod/dataset.py eval/acqpod/asr/ tests/eval/`，並 `git rm` 兩個舊檔，訊息是 `refactor(eval): 27-episode dataset module with question ids`。

---

### Task 2: 產品 ASR 換 turbo，拆成轉錄與寫入兩個函式

**Files:**
- Modify: `app/config.py`、`app/tasks/speech_tasks.py`、`app/db/vector_store.py`、`requirements.txt`、`Dockerfile`、`tests/conftest.py`、`tests/test_tasks.py`、`tests/test_config.py`、`tests/test_vector_store.py`

**Interfaces:**
- Produces（`app.tasks.speech_tasks`）：
  - `get_asr_pipeline() -> BatchedInferencePipeline`：`lru_cache(maxsize=1)`。用 `WhisperModel(settings.ASR_MODEL, device=settings.ASR_DEVICE, compute_type=settings.ASR_COMPUTE_TYPE)` 建模型，再包成 `BatchedInferencePipeline(model=...)`。
  - `transcribe(audio_path: str, initial_prompt: str | None = None, hotwords: str | None = None) -> str`：
    - 呼叫 `pipeline.transcribe(audio_path, batch_size=settings.ASR_BATCH_SIZE, language=settings.ASR_LANGUAGE, **opts)`。
    - `opts` 只放有給值的 `initial_prompt` / `hotwords`。
    - 回傳 `" ".join(s.text.strip() for s in segments).strip()`。
  - `split_transcript(transcript: str, filename: str) -> list[Document]`：
    - 用 `RecursiveCharacterTextSplitter(chunk_size=settings.CHUNK_SIZE, chunk_overlap=settings.CHUNK_OVERLAP)` 切段。
    - 每個 chunk 的 metadata 是 `{"source_audio": filename, "chunk_id": i}`，`i` 從 0 起算。
  - `index_transcript(transcript: str, filename: str, collection_name: str | None = None) -> int`：
    - 逐字稿是空白時回傳 0，不碰 vector store。
    - 否則 `get_vector_store(collection_name).add_documents(chunks)`，回傳 chunk 數。
  - `process_audio_task(audio_path, filename, transcript_path)`：依序呼叫 `transcribe`、寫逐字稿檔、`index_transcript(transcript, filename)`、`update_status(..., "completed")`。失敗時的行為不變。
  - **import 時不載入任何模型、不連 Qdrant**：web 也會 import 這個模組，而 web 沒有 GPU。
- Produces（`app.db.vector_store`）：
  - `get_embeddings()`、`get_sparse_embeddings()`：各自 `lru_cache(maxsize=1)`。
  - `get_vector_store(collection_name: str | None = None)`：`lru_cache(maxsize=None)`，依名稱快取，`None` 代表 `settings.QDRANT_COLLECTION`。
  - `get_llm(temperature: float | None = None, seed: int | None = None)`：`lru_cache(maxsize=None)`。只有給值時才把 `temperature` / `seed` 傳給 `OllamaLLM`。
- Settings：刪掉 `WHISPER_MODEL`，新增 `ASR_MODEL="large-v3-turbo"`、`ASR_DEVICE="cuda"`、`ASR_COMPUTE_TYPE="float16"`、`ASR_BATCH_SIZE=16`、`ASR_LANGUAGE="en"`。

- [ ] **Step 1: 改 `tests/conftest.py`**：拿掉假的 `whisper`，改成 `sys.modules["faster_whisper"] = MagicMock()`（`mock_faster_whisper`）。
- [ ] **Step 2: 寫失敗的測試**

  `tests/test_tasks.py` 整個重寫，`seg(t)` 是有 `.text` 屬性的物件：

```python
def test_importing_speech_tasks_loads_no_model():
    fw = sys.modules["faster_whisper"]; fw.WhisperModel.reset_mock()
    importlib.reload(speech_tasks)
    fw.WhisperModel.assert_not_called()

def test_get_asr_pipeline_builds_turbo_on_gpu():
    fw = sys.modules["faster_whisper"]; speech_tasks.get_asr_pipeline.cache_clear()
    p = speech_tasks.get_asr_pipeline()
    fw.WhisperModel.assert_called_once_with("large-v3-turbo", device="cuda", compute_type="float16")
    fw.BatchedInferencePipeline.assert_called_once_with(model=fw.WhisperModel.return_value)
    assert p is fw.BatchedInferencePipeline.return_value

def test_transcribe_joins_segments_with_turbo_settings():
    pipe = MagicMock(); pipe.transcribe.return_value = ([seg(" Hello "), seg("world. ")], MagicMock())
    with patch("app.tasks.speech_tasks.get_asr_pipeline", return_value=pipe):
        assert speech_tasks.transcribe("a.mp3") == "Hello world."
    pipe.transcribe.assert_called_once_with("a.mp3", batch_size=16, language="en")

def test_transcribe_passes_prompt_and_hotwords_only_when_given():
    # initial_prompt="P" → kwargs contain initial_prompt="P" and no "hotwords"; hotwords="H" → the reverse

def test_split_transcript_numbers_chunks_and_sets_source():
    docs = speech_tasks.split_transcript("word " * 600, "ep.mp3")   # 3000 chars → >= 3 chunks
    assert len(docs) >= 3
    assert [d.metadata for d in docs] == [{"source_audio": "ep.mp3", "chunk_id": i} for i in range(len(docs))]

def test_index_transcript_writes_to_the_named_collection():
    with patch("app.tasks.speech_tasks.get_vector_store") as gvs:
        n = speech_tasks.index_transcript("some text", "ep.mp3", "acqpod_baseline")
    gvs.assert_called_once_with("acqpod_baseline"); assert n == 1
    gvs.return_value.add_documents.assert_called_once()

@pytest.mark.parametrize("text", ["", "   \n"])
def test_index_transcript_skips_empty_transcript(text):
    with patch("app.tasks.speech_tasks.get_vector_store") as gvs:
        assert speech_tasks.index_transcript(text, "ep.mp3") == 0
    gvs.assert_not_called()

def test_process_audio_task_success(tmp_path):  # transcribe patched → file written, index_transcript(text, "test.wav"), status "completed"
def test_process_audio_task_handles_silent_audio(tmp_path):
    # transcribe patched to return "", get_vector_store patched: task returns {"filename": ..., "status": "completed"},
    # update_status(..., "completed") called, add_documents never called, transcript file is empty
def test_process_audio_task_failure():  # transcribe raises RuntimeError("CUDA OOM") → status "failed: CUDA OOM", re-raised
```

  `tests/test_config.py`：預設值 `ASR_MODEL == "large-v3-turbo"`、`ASR_BATCH_SIZE == 16`；用 env 覆寫 `ASR_MODEL=medium` 會生效。

  `tests/test_vector_store.py` 新增兩個測試：
  - `test_get_vector_store_is_cached_per_collection`：用 monkeypatch 把 `get_client` 換成 in-memory、`get_embeddings` 換成 `DeterministicFakeEmbedding(size=8)`、`get_sparse_embeddings` 換成 `FakeSparseEmbeddings()`，然後檢查：
    - 同名稱兩次拿到同一物件。
    - `"a"` 和 `"b"` 拿到不同物件，兩個 collection 都存在。
  - `test_get_llm_passes_sampling_only_when_given`：patch `langchain_ollama.OllamaLLM`，檢查：
    - `get_llm()` 的 kwargs 沒有 `temperature` / `seed`。
    - `get_llm(temperature=0.0, seed=42)` 的 kwargs 有這兩個值。
- [ ] **Step 3: 確認測試失敗**：跑 `DTEST tests/`，預期新測試失敗（`AttributeError: transcribe` 等）。
- [ ] **Step 4: 實作**
  - `requirements.txt`：刪掉 `openai-whisper==20250625`，加上 `faster-whisper==1.2.1`、`nvidia-cublas-cu12==<x>`、`nvidia-cudnn-cu12==<y>`。`<x>`、`<y>` 用這個指令解出來：`docker run --rm --entrypoint bash rag-demo-worker -c "pip install -q faster-whisper==1.2.1 nvidia-cublas-cu12 'nvidia-cudnn-cu12==9.*' && pip freeze | grep -E 'nvidia-(cublas|cudnn)-cu12|ctranslate2'"`，cudnn 要是 9.x。
  - `Dockerfile` 在 `pip install` 之後加：`ENV LD_LIBRARY_PATH=/usr/local/lib/python3.11/site-packages/nvidia/cublas/lib:/usr/local/lib/python3.11/site-packages/nvidia/cudnn/lib`。
- [ ] **Step 5: 跑測試確認通過**：`DTEST tests/`，預期全部 passed。
- [ ] **Step 6: Commit**：`git add app/ requirements.txt Dockerfile tests/`，訊息是 `feat(asr): faster-whisper turbo on GPU, split transcribe and index_transcript`。

---

### Task 3: 檢索與生成拆成可 import 的函式

**Files:**
- Modify: `app/services/rag_service.py`、`tests/test_services_rag.py`

**Interfaces:**
- Consumes: `get_vector_store(collection_name)`、`get_llm(temperature, seed)`（Task 2）。
- Produces（`app.services.rag_service`，import 時不連 Qdrant、不建 LLM）：
  - `retrieve(question: str, k: int | None = None, collection_name: str | None = None) -> list[Document]`：等於 `get_vector_store(collection_name).similarity_search(question, k=k or settings.RAG_TOP_K)`，排序和現在的 hybrid retriever 相同。
  - `build_context(docs: list[Document]) -> str`：格式不變，`"\n[Chunk {chunk_id}]\n{page_content}\n"` 逐一串接。
  - `generate(question: str, docs: list[Document], llm=None) -> str`：`str((llm or get_llm()).invoke(build_prompt(build_context(docs), question)))`，例外照原樣拋出。
  - `ask_question(question) -> dict`：回傳格式、沒有文件時的訊息、HTTP 500 的行為都不變。拿掉 `build_hybrid_retriever`。

- [ ] **Step 1: 改寫 `tests/test_services_rag.py`**
  - `test_retrieve_uses_top_k_and_named_collection`：patch `rag_service.get_vector_store`，檢查兩件事：
    - `retrieve("q", collection_name="c")` 會呼叫 `get_vector_store("c")`，並呼叫 `similarity_search("q", k=5)`。
    - 給 `k=3` 時傳的是 `k=3`。
  - `test_generate_puts_chunk_ids_and_text_in_prompt`：用 fake llm 記下 prompt，檢查 prompt 含 `"[Chunk 3]"` 和文件文字，且 question 在 prompt 裡。
  - 沿用現有的三個 `ask_question` 測試，改成 patch `retrieve` 和 `get_llm`。
- [ ] **Step 2: 確認測試失敗**：跑 `DTEST tests/test_services_rag.py`。
- [ ] **Step 3: 實作。**
- [ ] **Step 4: 跑測試確認通過**：`DTEST tests/`，預期全部 passed。
- [ ] **Step 5: Commit**：`git add app/services/rag_service.py tests/test_services_rag.py`，訊息是 `refactor(rag): importable retrieve/generate with collection and llm parameters`。

---

### Task 4: worker 上 GPU、重建 image、在真實環境驗證、smoke test（1a 完成）

**Files:**
- Modify: `docker-compose.yml`、`docs/environment-reference.md`
- Test: `tests/test_compose.py`

- [ ] **Step 1: 寫失敗的測試** `tests/test_compose.py`，用 PyYAML 讀 `docker-compose.yml`：

```python
def test_compose_worker_runs_one_task_with_gpu():
    w = yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8"))["services"]["worker"]
    assert "--concurrency=1" in w["command"]
    dev = w["deploy"]["resources"]["reservations"]["devices"][0]
    assert dev["driver"] == "nvidia" and dev["capabilities"] == ["gpu"]
    assert w["deploy"]["resources"]["limits"]["memory"] == "6G"
```

- [ ] **Step 2: 確認測試失敗**：`DTEST tests/test_compose.py`。
- [ ] **Step 3: 改 `docker-compose.yml` 的 worker**
  - command 結尾加 `--concurrency=1`。
  - `deploy.resources.limits.memory: 6G`：一集 4 小時的音檔解碼成 16 kHz float32 約 1 GB，再加上模型載入。
  - `reservations.devices: [{driver: nvidia, count: 1, capabilities: [gpu]}]`。
- [ ] **Step 4: 跑測試確認通過**：`DTEST tests/`。
- [ ] **Step 5: 重建並啟動**
  - `docker compose -p rag-demo up -d --build redis qdrant web worker`。
  - 確認 `docker image ls rag-demo-worker` 的建立時間是剛剛。
  - 確認 `docker compose -p rag-demo ps` 四個服務都是 Up。
- [ ] **Step 6: 在真實 GPU 上驗證轉錄函式**
  - 先跑 `ollama stop qwen3:8b`，再跑 `docker compose -p rag-demo stop worker`。
  - 用 ffmpeg 產生 10 秒靜音檔：`docker run --rm -v "${PWD}\eval\datasets:/d" --entrypoint ffmpeg rag-demo-worker -v error -y -f lavfi -i anullsrc=r=16000:cl=mono -t 10 /d/smoke/silence_10s.wav`。
  - 在 `--gpus all` 的一次性容器裡跑 `python -c "from app.tasks.speech_tasks import transcribe; print(repr(transcribe('eval/datasets/smoke/qualcomm_60s.mp3'))); print(repr(transcribe('eval/datasets/smoke/silence_10s.wav')))"`。容器要掛 repo 和 `rag-demo_hf_cache`。
  - 預期：第一行含 `1937` 和 `Paris`，第二行是 `''`。
  - 如果出現 `libcublas.so.12 is not found`，回頭檢查 Dockerfile 的 `LD_LIBRARY_PATH` 和 `site-packages` 的實際路徑。
- [ ] **Step 7: 跑完整上傳流程的 smoke test**
  - 先跑 `docker compose -p rag-demo start worker`。
  - 照 `docs/environment-reference.md` 第 3 節的指令依序做：上傳 → 等狀態變成 completed → point 數 > 0 → 提問 → 重複上傳。
  - 預期：回答含 `1937`；重複上傳回 `Audio already uploaded and indexed.`。
  - 若提問時 Ollama 因顯存不足失敗或極慢，先 `docker compose -p rag-demo restart worker` 釋放 turbo 再問，並把這件事記進文件。
- [ ] **Step 8: 靜音檔上傳**：上傳 `silence_10s.wav`，預期狀態是 `completed`，collection 的 point 數沒有增加。
- [ ] **Step 9: 更新 `docs/environment-reference.md`**
  - 「GPU in Docker」：
    - worker 現在要求 GPU、concurrency 1。
    - faster-whisper 和 cu12 wheels 已經在 image 裡，`LD_LIBRARY_PATH` 由 Dockerfile 設定。
    - 已知限制：turbo（約 5.3 GB）和 Ollama 的 qwen3:8b 共用 8 GB，同時轉錄和回答可能顯存不足，產品不強制輪流。
    - worker 第一次轉錄後會一直佔著顯存。
  - 「Full stack」：
    - 在 worktree 裡要加 `-p rag-demo`。
    - smoke test 改成用 `docker compose -p rag-demo`。
    - 第 1 節的「35 passed」和 Whisper 字樣更新。
  - 「Last verified」日期更新。
- [ ] **Step 10: Commit**：`git add docker-compose.yml tests/test_compose.py docs/environment-reference.md`，訊息是 `feat(worker): run turbo ASR on the GPU, one task at a time; smoke-tested`。

---

### Task 5: 評估執行器、27 集 baseline 轉錄與 baseline collection（1b）

**Files:**
- Create: `eval/docker_eval.ps1`、`eval/acqpod/build_index.py`
- Modify: `eval/acqpod/asr/transcribe.py`（改用產品的 `transcribe`）
- Delete: `eval/acqpod/asr/run_gpu.sh`（image 裡已經有 faster-whisper，由 `docker_eval.ps1 -Gpu` 取代）
- Test: `tests/eval/test_build_index.py`、`tests/eval/test_transcribe_cli.py`
- Results: `eval/results/02-baseline/transcripts/{<ep>.txt ×27, timing.json}`、`eval/results/01-setup/index_acqpod_baseline.json`

**Interfaces:**
- Consumes: `transcribe`、`index_transcript`（Task 2），`EPISODES`（Task 1）。
- Produces:
  - `eval/docker_eval.ps1 [-Gpu] <module> [args...]`，在 PowerShell 執行，跑：
    `docker run --rm [--gpus all] --network rag-demo_default --add-host host.docker.internal:host-gateway -e QDRANT_URL=http://qdrant:6333 -e OLLAMA_HOST=http://host.docker.internal:11434 -e FASTEMBED_CACHE_PATH=/root/.cache/huggingface/fastembed -v rag-demo_hf_cache:/root/.cache/huggingface -v "${PWD}:/src" -v "$env:USERPROFILE\acqpod-judge:/judge" -w /src --entrypoint bash rag-demo-worker -c "pip install -q -r eval/requirements.txt && python -m <module> <args>"`。
    `$env:USERPROFILE\acqpod-judge` 不存在時先建立。
  - `python -m eval.acqpod.asr.transcribe --out-dir DIR --variant {baseline,prompt,hotwords} [--episodes a,b] [--force]`：
    - 寫出 `DIR/<variant>/<ep>.txt` 和 `timing.json`（`audio_s`、`asr_s`、`rtfx`、`peak_vram_mib`）。
    - prompt 和 hotwords 兩種變體照舊用 `build_prompt`，只是改成呼叫產品的 `transcribe(path, initial_prompt=... | hotwords=...)`。
    - `audio_s` 用 `ffprobe -v error -show_entries format=duration -of csv=p=0`。
  - `pending_episodes(out: Path, episodes: list[str], force: bool) -> list[str]`：跳過已有 `.txt` 的集數，51 分鐘的工作中斷後可以續跑。續跑時 `timing.json` 要和舊內容合併。
  - `load_transcripts(folder: Path, episodes=EPISODES) -> dict[str, str]`：缺任何一集就 `FileNotFoundError`，列出所有缺的集數。
  - `prepare_collection(client: QdrantClient, name: str, recreate: bool) -> None`：
    - collection 存在且有 point、又沒給 `recreate` 時，`ValueError("… already has N points; pass --recreate")`。
    - `recreate=True` 時先刪掉。
  - `python -m eval.acqpod.build_index --transcripts DIR --collection NAME [--recreate]`：
    - 每集呼叫 `index_transcript(text, f"{ep}.mp3", NAME)`。
    - 寫出 `eval/results/01-setup/index_<NAME>.json`（`{ep: chunk 數}`、總數、`CHUNK_SIZE`、`CHUNK_OVERLAP`、`EMBEDDING_MODEL`）。
  - collection 命名：`acqpod_<variant>`，baseline 是 `acqpod_baseline`。

- [ ] **Step 1: 寫失敗的測試**
  - `test_pending_episodes_skips_finished`：已有 `a.txt` → `["b"]`；`force=True` → `["a", "b"]`。
  - `test_load_transcripts_lists_every_missing_episode`：錯誤訊息同時含 `"b"` 和 `"c"`。
  - `test_prepare_collection_refuses_non_empty_without_recreate`：用 in-memory client 加 `ensure_collection`，upsert 1 點。
  - `test_prepare_collection_recreate_deletes`：檢查之後 collection 不存在。
  - `test_prepare_collection_accepts_missing_or_empty`。
- [ ] **Step 2: 確認測試失敗**：`DTEST tests/eval/`。
- [ ] **Step 3: 實作** `docker_eval.ps1`、`transcribe.py`、`build_index.py`，並刪掉 `run_gpu.sh`。
- [ ] **Step 4: 跑測試確認通過**：`DTEST tests/`。
- [ ] **Step 5: 轉錄 27 集**
  - 先跑 `ollama stop qwen3:8b`，再跑 `docker compose -p rag-demo stop worker`。
  - 在背景跑 `.\eval\docker_eval.ps1 -Gpu eval.acqpod.asr.transcribe --out-dir eval/results/01-setup/asr --variant baseline`，約 51 分鐘。輸出之後搬到 `eval/results/02-baseline/transcripts/`。
  - 預期：27 個 `.txt` 都非空，`timing.json` 有 27 筆，RTFx 約 80–95，`audio_s` 合計約 75.5 小時。
- [ ] **Step 6: 建 baseline collection**
  - 跑 `.\eval\docker_eval.ps1 eval.acqpod.build_index --transcripts eval/results/02-baseline/transcripts --collection acqpod_baseline`。
  - 預期：`index_acqpod_baseline.json` 的 27 集 chunk 數都 > 0。
  - 用 Qdrant 的 `/collections/acqpod_baseline/points/count` 查到的 point 數要等於總數。
- [ ] **Step 7: Commit**：`git add eval/docker_eval.ps1 eval/acqpod/ tests/eval/ eval/results/01-setup/`，並 `git rm eval/acqpod/asr/run_gpu.sh`，訊息是 `feat(eval): baseline turbo transcripts of the 27 episodes and the acqpod_baseline collection`。

---

### Task 6: 命中判定與 retrieval 指標

**Files:**
- Create: `eval/acqpod/rag/__init__.py`、`eval/acqpod/rag/hit.py`
- Test: `tests/eval/test_hit.py`

**Interfaces:**
- Consumes: `metrics.tokens`。
- Produces（`eval.acqpod.rag.hit`）：
  - `@dataclass(frozen=True) class Span`，欄位：`qid: str`、`file_name: str`、`group: int`、`text: str`、`start: int`、`end: int`。
  - `coverage(span_text: str, chunk_text: str) -> float`：兩邊都用 `tokens()` 正規化，算 `Σ_w min(span_count[w], chunk_count[w]) / span 的 token 數`。跟順序無關，也不依賴 chunk 邊界。
  - `first_hit_rank(groups: list[list[Span]], retrieved: list[tuple[str, str]], threshold: float) -> int | None`：
    - `retrieved` 是依名次排列的 `(集數 file_name, chunk 文字)`。
    - 回傳最小的名次 r（從 1 起算），使前 r 名裡**每個群組**都至少有一個 span，在**同一集**的某個 chunk 上 coverage ≥ threshold。
    - 找不到回傳 `None`；`groups` 為空時 `ValueError`。
  - `retrieval_summary(ranks: dict[str, int | None], ks=(1, 3, 5)) -> dict`：回傳 `{"n", "hit@1", "hit@3", "hit@5", "mrr"}`，沒命中的 RR 是 0。
  - `load_evidence(path: Path) -> dict[str, list[list[Span]]]`：讀 `frozen/evidence.jsonl`，依 qid 和群組分組。
  - `load_config() -> dict`：讀 `eval/acqpod/frozen/config.json`，鍵有 `hit_threshold`、`judge_prompt`、`judge_votes`。

- [ ] **Step 1: 寫失敗的測試**

```python
def test_coverage_counts_span_tokens_found_in_chunk():
    assert coverage("Hedy Lamarr escaped to Paris in 1937", "so she escaped to Paris in 1937, disguised") == pytest.approx(5 / 7)

def test_coverage_respects_multiplicity_and_normalization():
    assert coverage("the the the", "the") == pytest.approx(1 / 3)
    assert coverage("Hedy‘s plan", "hedys PLAN.") == 1.0

def test_first_hit_rank_needs_every_group():
    a, b = [span("q1", "ep", 0, "alpha beta gamma")], [span("q1", "ep", 1, "delta epsilon zeta")]
    got = [("ep", "alpha beta gamma"), ("ep", "noise"), ("ep", "delta epsilon zeta")]
    assert first_hit_rank([a, b], got, 0.5) == 3

def test_first_hit_rank_any_alternative_in_group_counts():  # group [span X, span Y], only Y retrieved at rank 2 → 2
def test_first_hit_rank_requires_same_episode():  # identical text from "other" episode → None
def test_first_hit_rank_below_threshold_is_miss():  # coverage 0.4, threshold 0.5 → None
def test_first_hit_rank_rejects_question_without_evidence():  # [] → ValueError

def test_retrieval_summary():
    s = retrieval_summary({"a": 1, "b": 3, "c": None, "d": 2})
    assert s == {"n": 4, "hit@1": 0.25, "hit@3": 0.75, "hit@5": 0.75, "mrr": pytest.approx((1 + 1/3 + 0 + 0.5) / 4)}
```

- [ ] **Step 2: 確認測試失敗**：`DTEST tests/eval/test_hit.py`。
- [ ] **Step 3: 實作 `hit.py`。**
- [ ] **Step 4: 跑測試確認通過**：`DTEST tests/`。
- [ ] **Step 5: Commit**：`git add eval/acqpod/rag/ tests/eval/test_hit.py`，訊息是 `feat(eval): token-coverage hit judgment and retrieval metrics`。

---

### Task 7: 證據標註：候選、審查、凍結（人工關卡）

**Files:**
- Create: `eval/acqpod/evidence/__init__.py`、`eval/acqpod/evidence/candidates.py`、`eval/acqpod/evidence/review.py`
- Test: `tests/eval/test_evidence.py`
- Results: `eval/results/01-setup/evidence/{candidates.jsonl, evidence_draft.json, evidence_review.md, flagged.json}`
- Frozen: `eval/acqpod/frozen/evidence.jsonl`

**Interfaces:**
- Consumes: `load_questions`、`load_reference`、`EPISODES`、`tokens`、`Span`。
- Produces（`candidates.py`）：
  - `STOPWORDS: frozenset[str]`：模組內固定的小型英文停用詞表，至少要有 the a an and of in on for with to from at by is was were what who which how when did do does that this it its as be。
  - `answer_keywords(answer: str) -> list[str]`：`human_answer` 中含數字、或首字母大寫的 token（原本的大小寫），去掉 STOPWORDS，去重後保持順序。
  - `own_episode_windows(question: str, answer: str, transcript: str, top_n: int = 5, window_sentences: int = 3) -> list[Window]`：
    - 用 `(?<=[.?!])\s+` 切句，以連續 3 句為一窗、每次移一句。
    - 分數 = 窗內出現的 question∪answer 非停用詞 token 種類數；同分時前面的窗優先。
    - `Window` 的欄位：`start: int`、`end: int`、`score: int`、`text: str`。
  - `cross_episode_hits(keywords: list[str], transcripts: dict[str, str], own: str, radius: int = 300, limit: int = 10) -> list[Hit]`：
    - 在 `own` 以外的集數裡，以 `keywords[0]` 每次出現的位置為中心取 ±radius 字元的窗（不分大小寫）。
    - 窗內要含全部 keywords 才算。
    - 沒有 keyword 時回傳 `[]`。
    - `Hit` 的欄位：`file_name`、`start`、`end`、`text`。
  - CLI `python -m eval.acqpod.evidence.candidates`：
    - 寫出 `candidates.jsonl`，每題一列：`qid`、`question`、`human_answer`、`file_name`、`own_windows`、`cross_hits`。
    - 寫出 `evidence_draft.json` 骨架。檔案已存在時拒絕覆寫。
- Produces（`review.py`）：
  - 草稿格式，每題一個物件：`{"qid", "question", "human_answer", "file_name", "groups": [[{"file_name", "text"}]], "flags": [], "note": "", "confirmed": false}`。
  - `FLAGS = {"answer_not_in_transcript", "answer_not_unique", "ambiguous_wording"}`：5.3 的三個檢查標準。
  - `render_review(draft: list[dict], transcripts: dict[str, str]) -> str`：Markdown，每題列出：
    - 題目、`human_answer`。
    - 每個群組的每個 span，加前後各 200 字的上下文。
    - 草擬的 flags 和 note。
    - 三項檢查標準。
  - `freeze(draft: list[dict], transcripts: dict[str, str]) -> list[Span]`：一次收集所有問題後拋 `EvidenceError`，訊息逐行寫題號和原因。檢查規則：
    - 每題都要 `confirmed: true`。
    - flags 只能是 `FLAGS` 裡的值。
    - 沒有 flag 的題目要至少有一個群組，每個群組至少一個 span。
    - span 的 `file_name` 要在 `EPISODES` 裡。
    - span 的 `text` 要在該集參考稿裡**剛好出現一次**（`str.find` 加 `str.count`）。
    - `group` 依草稿裡的順序從 0 編號，`start`、`end` 是字元起訖位置。
  - CLI：
    - `python -m eval.acqpod.evidence.review render`：寫出 `evidence_review.md`。
    - `python -m eval.acqpod.evidence.review freeze`：寫出 `frozen/evidence.jsonl`（每個 span 一列，`Span` 的欄位）和 `flagged.json`（`[{qid, flags, note}]`）。

- [ ] **Step 1: 寫失敗的測試**

```python
def test_answer_keywords_keeps_numbers_and_names():
    assert answer_keywords("In 1937, Hedy Lamarr") == ["1937", "Hedy", "Lamarr"]

def test_own_episode_windows_ranks_answer_window_first():
    t = "Intro talk here. More intro. She fled to Paris. It was 1937. Then Hollywood. Unrelated. Also unrelated."
    w = own_episode_windows("What year did she flee to Paris?", "1937", t, top_n=1)[0]
    assert "Paris" in w.text and "1937" in w.text and t[w.start:w.end] == w.text

def test_cross_episode_hits_needs_all_keywords_and_skips_own_episode():
    tr = {"own": "Hedy Lamarr 1937", "x": "... Hedy Lamarr left in 1937 ...", "y": "Hedy Lamarr only"}
    hits = cross_episode_hits(["Hedy", "1937"], tr, own="own")
    assert [h.file_name for h in hits] == ["x"]

def test_freeze_computes_offsets_and_groups():
def test_freeze_rejects_unconfirmed_entries():
def test_freeze_rejects_text_not_found_or_repeated():
    # one span absent, another occurring twice → one EvidenceError whose message names both qids
def test_freeze_allows_flagged_question_without_evidence():
def test_freeze_rejects_unflagged_question_without_evidence_and_unknown_flags():
```

- [ ] **Step 2: 確認測試失敗**：`DTEST tests/eval/test_evidence.py`。
- [ ] **Step 3: 實作 `candidates.py`、`review.py`。**
- [ ] **Step 4: 跑測試確認通過**：`DTEST tests/`。
- [ ] **Step 5: 產生候選**：跑 `.\eval\docker_eval.ps1 eval.acqpod.evidence.candidates`，預期 80 列。
- [ ] **Step 6: 草擬證據**。由實作者（LLM）逐題讀 `candidates.jsonl`，必要時打開參考稿，填 `evidence_draft.json`：
  - span 從參考稿逐字複製，1–3 句，只涵蓋回答所需的事實。
  - 同一事實的替代說法放同一群組；需要多個分散事實的題目，每個事實一個群組。
  - 其他集數的候選，只有真的能回答問題時才收入。
  - 依三項標準草擬 flags，在 note 寫理由。
  - `confirmed` 一律留 `false`。
  - 填完跑 `review render`。
- [ ] **Step 7: Commit 草稿**：`git add eval/acqpod/evidence/ tests/eval/test_evidence.py eval/results/01-setup/evidence/`，訊息是 `feat(eval): evidence candidates and draft labels for review`。
- [ ] **Step 8: 人工關卡，停下來等使用者**
  - 請使用者對照 `evidence_review.md`，在 `evidence_draft.json` 逐題確認或修改 span、群組、flags，並把 `confirmed` 改成 `true`。
  - 使用者改完以前不要往下做。
- [ ] **Step 9: 凍結**
  - 跑 `.\eval\docker_eval.ps1 eval.acqpod.evidence.review freeze`。
  - 有 `EvidenceError` 時，把訊息原文交給使用者修正，不要自己改使用者確認過的內容。
  - 成功後重跑 `render`，讓審查檔和凍結版一致。
- [ ] **Step 10: Commit**：`git add eval/acqpod/frozen/evidence.jsonl eval/results/01-setup/evidence/`，訊息是 `feat(eval): freeze user-confirmed evidence labels`。

---

### Task 8: 證據在 baseline ASR 稿的重疊度分布，凍結命中門檻

**Files:**
- Create: `eval/acqpod/evidence/overlap.py`
- Test: `tests/eval/test_overlap.py`
- Results: `eval/results/01-setup/evidence/overlap.md`、`overlap.jsonl`
- Frozen: `eval/acqpod/frozen/config.json`

**Interfaces:**
- Consumes: `split_transcript`（Task 2，和 collection 用同一個切段）、`coverage`、`load_evidence`。
- Produces：
  - `span_overlaps(spans: list[Span], chunks: dict[str, list[str]]) -> list[dict]`：`chunks` 是 `{集數: [依 chunk_id 排列的 chunk 文字]}`。每個 span 一列：
    - `best`：該集 chunk 的最高 coverage。
    - `best_chunk`。
    - `runner_up`：和 `best_chunk` 距離大於 1 的 chunk 中最高的 coverage，用來估計誤判命中的風險。
  - `overlap_markdown(rows: list[dict], threshold: float, chunks) -> str`：內容有：
    - `best` 和 `runner_up` 的 10 格分布表（[0, 0.1) … [0.9, 1.0]）。
    - `best < threshold` 的 span 清單，附 span 原文和最佳 ASR chunk 的開頭 300 字。
    - `runner_up ≥ threshold` 的 span 數。
  - CLI `python -m eval.acqpod.evidence.overlap --transcripts eval/results/02-baseline/transcripts --threshold T`。
  - `config.json` 的初始內容：`{"hit_threshold": T}`，後面的 task 會再加鍵。

- [ ] **Step 1: 寫失敗的測試**
  - `test_span_overlaps_best_and_runner_up_skip_neighbours`：3 個 chunk 時，鄰近的 chunk 不算進 runner_up；5 個 chunk 時，runner_up 取距離 ≥ 2 的 chunk。
  - `test_overlap_markdown_lists_spans_below_threshold`。
- [ ] **Step 2: 確認測試失敗**，再實作，然後確認通過：`DTEST tests/`。
- [ ] **Step 3: 用 0.5 跑一次**：`.\eval\docker_eval.ps1 eval.acqpod.evidence.overlap --transcripts eval/results/02-baseline/transcripts --threshold 0.5`。
- [ ] **Step 4: 決定門檻並寫明**（spec 1c，由實作者決定）
  - 逐一看 `best < 0.5` 的 span：如果 ASR chunk 明顯就是那段話（只是轉錄有錯），表示門檻誤殺，就降低門檻。
  - 如果 `runner_up ≥` 門檻的 span 不少，表示有誤判命中的風險，就提高門檻。
  - 在 `overlap.md` 開頭寫下選定的值、理由，以及這個值下兩種錯誤各有幾個 span。
  - 寫進 `config.json`。
- [ ] **Step 5: 回報使用者**：告知選定的門檻和理由，不必等回覆。
- [ ] **Step 6: Commit**：`git add eval/acqpod/evidence/overlap.py tests/eval/test_overlap.py eval/results/01-setup/evidence/ eval/acqpod/frozen/config.json`，訊息是 `feat(eval): evidence overlap on baseline ASR, freeze hit threshold`。

---

### Task 9: RAG 評估執行器與 retrieval 計分

**Files:**
- Create: `eval/acqpod/rag/run.py`、`eval/acqpod/rag/score.py`
- Test: `tests/eval/test_rag_run.py`

**Interfaces:**
- Consumes: `retrieve`、`generate`（Task 3），`get_llm`、`get_client`（Task 2），`first_hit_rank`、`retrieval_summary`、`load_evidence`、`load_config`（Task 6），`load_questions`。
- Produces（`run.py`）：
  - `EVAL_TEMPERATURE = 0.0`、`EVAL_SEED = 42`。
  - `require_collection(client, name: str) -> int`：collection 不存在或 point 數是 0 時 `ValueError`，否則回傳 point 數。
  - `run_questions(questions: list[Question], retrieve_fn, generate_fn) -> list[dict]`：每題一列，`{"qid", "question", "retrieved": [{"rank", "file_name", "chunk_id", "text"}], "answer"}`。
    - `rank` 從 1 起算。
    - `file_name` 是 `source_audio` 去掉副檔名，例如 `"qualcomm.mp3"` 變成 `"qualcomm"`。
  - CLI `python -m eval.acqpod.rag.run --collection NAME --out DIR`：
    - 先 `require_collection`。
    - 再用 `retrieve(q, collection_name=NAME)` 和 `generate(q, docs, llm=get_llm(temperature=EVAL_TEMPERATURE, seed=EVAL_SEED))` 跑 80 題。
    - 寫出 `DIR/answers.jsonl` 和 `DIR/run.json`：`collection`、`k`、`EMBEDDING_MODEL`、`OLLAMA_MODEL`、temperature、seed、UTC 時間、`git rev-parse HEAD`（在容器裡讀不到 `.git` 時寫 `null`）。
- Produces（`score.py`）：
  - `score_run(rows: list[dict], evidence: dict, threshold: float, skip: set[str] = frozenset()) -> tuple[list[dict], dict]`：
    - 逐題回傳 `{"qid", "first_hit_rank"}`。
    - 沒有證據或在 `skip` 裡的題目不計，數量記在摘要的 `skipped`。
    - 摘要就是 `retrieval_summary` 的結果，另加 `skipped`、`threshold`。
  - CLI `python -m eval.acqpod.rag.score --run DIR [--skip-flagged]`：寫出 `DIR/retrieval.jsonl`、`retrieval.json`、`retrieval.md`。`--skip-flagged` 會略過 `flagged.json` 裡的題目。

- [ ] **Step 1: 寫失敗的測試**
  - `test_require_collection_rejects_missing_and_empty`：用 in-memory client 測三種情況，分別是不存在、空、有 1 點。
  - `test_run_questions_records_ranked_chunks_and_answer`：用 fake 的 retrieve 和 generate；兩份文件的 `source_audio` 是 `"qualcomm.mp3"`、`chunk_id` 是 4 和 9；預期 rank 是 1、2，`file_name` 是 `"qualcomm"`。
  - `test_score_run_skips_listed_and_unlabelled_questions`。
- [ ] **Step 2: 確認測試失敗**，再實作，然後確認通過：`DTEST tests/`。
- [ ] **Step 3: Commit**：`git add eval/acqpod/rag/ tests/eval/test_rag_run.py`，訊息是 `feat(eval): RAG eval runner with fixed sampling and retrieval scoring`。

---

### Task 10: Judge 評分包、讀回、快取、一致率

**Files:**
- Create: `eval/acqpod/judge/__init__.py`、`eval/acqpod/judge/prompts/v1.md`、`eval/acqpod/judge/pack.py`、`eval/acqpod/judge/agreement.py`
- Test: `tests/eval/test_judge.py`

**Interfaces:**
- Produces（`pack.py`）：
  - `@dataclass(frozen=True) class JudgeItem`，欄位：`key: str`（呼叫端自己的參照，例如 `"run1:q03"`、`"gpt4_with:q03"`，**不進待評檔**）、`question`、`human_answer`、`answer`。
  - `make_packs(items: list[JudgeItem], name: str, prompt_version: str, pack_root: Path, results_dir: Path, seed: int = 0, max_items: int = 200) -> list[str]`：
    - 依 `random.Random(seed)` 打亂順序，配給唯一的 8 位 hex 匿名 id，切成每包 ≤ `max_items` 筆。
    - pack id 是 `f"{name}-{i:02d}"`，`i` 從 1 起算。
    - 每包在 `pack_root/<pack_id>/` 寫兩個檔：
      - `INSTRUCTIONS.md`：`prompts/<prompt_version>.md` 的內容。
      - `to_grade.jsonl`：每列只有 `id`、`question`、`human_answer`、`answer`。
    - 在 `results_dir/<pack_id>/` 也寫一份同樣的兩個檔，再加上 `mapping.json`（`{id: key}`）和 `pack.json`（`pack_id`、`created`、`prompt_version`、`n`、`judge: "Claude Code (Opus 5.5), fresh session"`）。
  - `@dataclass class ReadBack`，欄位：`verdicts: dict[str, str]`（以 key 為索引）、`reasons: dict[str, str]`、`missing: list[str]`（key）。
  - `readback(pack_id: str, pack_root: Path, results_dir: Path) -> ReadBack`：讀 `pack_root/<pack_id>/verdicts.jsonl`。
    - 空行忽略。
    - 判定先 `strip().upper()`，必須是 `CORRECT` 或 `INCORRECT`。
    - 非 JSON 行、未知 id、重複 id、不合法判定，收集起來一次拋 `JudgeOutputError`。
    - 缺漏的 id 放進 `missing`，交給呼叫端用 `make_packs(name=f"{name}-retry")` 補評。
    - 成功時把 `verdicts.jsonl` 複製進 `results_dir/<pack_id>/`，並在 `pack.json` 加上 `graded` 日期（檔案的修改時間）。
  - `JudgeCache(path: Path)`，用 JSONL 存：
    - `key_of(prompt_version: str, question: str, answer: str) -> str`：三者用 `"\n"` 串接後取 sha256 hex。
    - `get(...) -> str | None`、`put(..., verdict)`。
  - `split_cached(items, cache, prompt_version) -> tuple[dict[str, str], list[JudgeItem]]`：回傳已有判定的 `{key: verdict}`，以及要送評的項目。
- Produces（`agreement.py`）：
  - `@dataclass class Agreement`，欄位：`n`、`overall`、`kappa`、`correct_class`、`incorrect_class`。
  - `agreement(gold: list[str], pred: list[str]) -> Agreement`：`gold` 只能是 CORRECT/INCORRECT，PARTIAL 要由呼叫端先排除。`pe == 1` 時，`kappa` 在 `po == 1` 是 1.0，否則是 0.0。
  - `passes(a: Agreement) -> bool`：`overall ≥ 0.80`、`kappa ≥ 0.6`，`correct_class` 和 `incorrect_class` 都 ≥ 0.70。
- `prompts/v1.md` 的內容：
  - 用途：你是評分員，判斷每個 `answer` 對 `question` 是否正確，以 `human_answer` 為標準答案。
  - CORRECT 的條件：答出 `human_answer` 的關鍵事實。措辭不同、多出正確的細節都可以；數字、年份、名稱要相符。
  - INCORRECT 的條件：缺少或抵觸關鍵事實、答非所問、說找不到答案，或同時給出互相矛盾的答案。
  - 只讀 `to_grade.jsonl`，只寫 `verdicts.jsonl`，不讀其他檔案、不上網、不執行程式。
  - 輸出格式：每個 id 一行 `{"id": "...", "verdict": "CORRECT"|"INCORRECT", "reason": "<一句話>"}`，每個 id 剛好一行。
  - 寫完後回報評了幾筆。

- [ ] **Step 1: 寫失敗的測試**

```python
def test_pack_is_blind_shuffled_and_split(tmp_path):
    items = [JudgeItem(f"run1:q{i:02d}", f"Q{i}", "A", f"ans {i}") for i in range(450)]
    ids = make_packs(items, "t", "v1", tmp_path / "packs", tmp_path / "res", seed=1)
    assert ids == ["t-01", "t-02", "t-03"]
    rows = [json.loads(l) for l in (tmp_path / "packs/t-01/to_grade.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 200 and set(rows[0]) == {"id", "question", "human_answer", "answer"}
    assert "run1" not in (tmp_path / "packs/t-01/to_grade.jsonl").read_text(encoding="utf-8")
    assert [r["question"] for r in rows[:5]] != ["Q0", "Q1", "Q2", "Q3", "Q4"]
    make_packs(items, "u", "v1", tmp_path / "p2", tmp_path / "r2", seed=1)
    again = [json.loads(l) for l in (tmp_path / "p2/u-01/to_grade.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["question"] for r in again] == [r["question"] for r in rows]   # same seed → same order
    # INSTRUCTIONS.md equals prompts/v1.md; mapping.json maps every id back to a key, 450 in total

def test_readback_accepts_lowercase_and_blank_lines_and_reports_missing(tmp_path):
def test_readback_rejects_duplicate_unknown_bad_verdict_and_non_json(tmp_path):
    # four bad lines → one JudgeOutputError mentioning all four problems
def test_cache_reuses_identical_answer_only_for_same_prompt_version(tmp_path):

def test_agreement_and_kappa():
    a = agreement(["CORRECT", "CORRECT", "CORRECT", "INCORRECT"], ["CORRECT", "CORRECT", "INCORRECT", "INCORRECT"])
    assert (a.n, a.overall, a.kappa) == (4, 0.75, pytest.approx(0.5))
    assert (a.correct_class, a.incorrect_class) == (pytest.approx(2 / 3), 1.0)

def test_agreement_constant_judge_has_zero_kappa():
    a = agreement(["CORRECT"] * 6 + ["INCORRECT"] * 4, ["CORRECT"] * 10)
    assert a.kappa == 0.0 and not passes(a)
```

- [ ] **Step 2: 確認測試失敗**，再實作，然後確認通過：`DTEST tests/`。
- [ ] **Step 3: Commit**：`git add eval/acqpod/judge/ tests/eval/test_judge.py`，訊息是 `feat(eval): blind judge packs, strict read-back, verdict cache, agreement metrics`。

---

### Task 11: Judge 驗證（5.4，人工關卡）

**Files:**
- Create: `eval/acqpod/judge/validate.py`
- Test: `tests/eval/test_judge_validate.py`
- Results: `eval/results/01-setup/judge-validation/{<pack_id>/, agreement_<version>.json, README.md}`
- Frozen: `eval/acqpod/frozen/config.json` 加上 `"judge_prompt"`

**Interfaces:**
- Consumes: `load_questions`、`make_packs`、`readback`、`agreement`、`passes`。
- Produces：
  - `validation_items(questions) -> list[JudgeItem]`：160 筆，key 是 `"gpt4_with:<qid>"` 和 `"gpt4_without:<qid>"`。
  - `score_validation(questions, verdicts: dict[str, str]) -> dict`：
    - 用資料集標籤比對；標籤是 PARTIAL 的不計入，但它們的判定列在 `"partial"`。
    - 回傳 `{"n_scored", "overall", "kappa", "correct_class", "incorrect_class", "passes", "by_set": {"with": …, "without": …}, "partial": [{key, gold, pred}], "disagreements": [{key, gold, pred, reason}]}`。
  - CLI `python -m eval.acqpod.judge.validate pack --prompt v1`：產生 `judge-validation-v1-01`，160 筆一包，不用快取，`pack_root` 是 `/judge`。
  - CLI `python -m eval.acqpod.judge.validate score --pack judge-validation-v1-01`：寫 `agreement_v1.json`，並在 README 的表加一列。

- [ ] **Step 1: 寫失敗的測試**
  - `test_validation_items_cover_both_sets`：160 筆，key 不重複。
  - `test_score_validation_excludes_partial_from_thresholds`：小例子，PARTIAL 判 CORRECT 不影響 `overall`，但會出現在 `partial`。
- [ ] **Step 2: 確認測試失敗**，再實作，然後確認通過：`DTEST tests/`。
- [ ] **Step 3: 產生 v1 評分包**：`.\eval\docker_eval.ps1 eval.acqpod.judge.validate pack --prompt v1`。
- [ ] **Step 4: 人工關卡，停下來等使用者**。請使用者：
  - 在 PowerShell 執行 `cd $env:USERPROFILE\acqpod-judge\judge-validation-v1-01; claude`。
  - 在新 session 裡輸入「請照 INSTRUCTIONS.md 評分。」。
  - 完成後告訴我。
- [ ] **Step 5: 讀回並計分**
  - 跑 `.\eval\docker_eval.ps1 eval.acqpod.judge.validate score --pack judge-validation-v1-01`。
  - 有 `missing` 就打包補評，回到 Step 4。
  - 有 `JudgeOutputError` 就把錯誤交給使用者，請 judge session 修正輸出。
- [ ] **Step 6: 判斷是否過門檻**
  - 通過：在 `config.json` 寫 `"judge_prompt": "v1"`。
  - 未通過：看 `disagreements` 找出系統性問題，例如對數字太嚴或太鬆、把「部分答對」判成 CORRECT。寫成 `prompts/v2.md`，在 README 記錄改了什麼和理由，回到 Step 3。最多到 v3。
  - v3 仍未通過：**停下來回報使用者**，不要降低門檻。
- [ ] **Step 7: 寫 `README.md`**：每版的四個數字和是否通過、PARTIAL 的處理方式（使用者決定）、「與資料集標籤的一致率，不保證等同人工」、「prompt 在同一批 160 筆上調，數字略偏樂觀」。
- [ ] **Step 8: Commit**：`git add eval/acqpod/judge/ tests/eval/test_judge_validate.py eval/results/01-setup/judge-validation/ eval/acqpod/frozen/config.json`，訊息是 `feat(eval): validate the blind judge on the GPT-4 answers, freeze judge prompt`。

---

### Task 12: 統計檢定與 5.2 採用規則

**Files:**
- Create: `eval/acqpod/stats.py`
- Test: `tests/eval/test_stats.py`

**Interfaces:**
- Produces：
  - `@dataclass class McNemar`，欄位：`b: int`（舊錯新對）、`c: int`（舊對新錯）、`p: float`。
  - `mcnemar_exact(old: list[bool], new: list[bool]) -> McNemar`：雙尾 exact，`p = min(1, 2·P(X ≤ min(b, c)))`，X ~ Binomial(b + c, 0.5)，用 `math.comb` 計算。`b + c == 0` 時 `p = 1.0`。長度不同時 `ValueError`。
  - `min_detectable_net(n_discordant: int, alpha: float = 0.05) -> int | None`：翻盤 n 題時，要顯著所需的最小淨多對題數 `2b − n`，做不到時回傳 `None`。
  - `@dataclass class Bootstrap`，欄位：`mean_diff`、`lo`、`hi`。
  - `paired_bootstrap(old: list[float], new: list[float], n_resamples: int = 10_000, seed: int = 0) -> Bootstrap`：重抽 `new − old`，取 2.5 和 97.5 百分位，用 `numpy.random.default_rng(seed)`。
  - `@dataclass class RetrievalDecision`，欄位：`status: str`（`"adopt"`、`"keep"`、`"needs_answers"`）、`rule: str`、`details: dict`。
  - `decide_retrieval(hit_old, hit_new, rr_old, rr_new, correct_old=None, correct_new=None) -> RetrievalDecision`，依 5.2：
    - 第 1 條：hit 的 `b > c` 且 `p < 0.05`。
    - 第 2 條：否則看 MRR 的 `lo > 0`。
    - 第 1 或 2 條成立、但沒給 correctness：`needs_answers`。
    - 第 3 條：correctness 的 `c > b` 且 `p < 0.05` 時 `keep`，否則 `adopt`。
    - 第 4 條：都不成立時 `keep`，即保留比較簡單的版本。
    - `rule` 寫明是依哪一條。

- [ ] **Step 1: 寫失敗的測試**，數值取自 `docs/evaluation-statistics.md`：

```python
@pytest.mark.parametrize("b,c,p", [(12, 2, 0.012939), (13, 3, 0.021271), (12, 4, 0.076813), (8, 0, 0.0078125), (5, 6, 1.0), (0, 0, 1.0)])
def test_mcnemar_exact_matches_reference_values(b, c, p):
    old = [False] * b + [True] * c + [True] * 5
    new = [True] * b + [False] * c + [True] * 5
    assert mcnemar_exact(old, new) == McNemar(b, c, pytest.approx(p, abs=1e-6))

@pytest.mark.parametrize("n,net", [(16, 10), (14, 10), (8, 8), (5, None)])
def test_min_detectable_net(n, net):
    assert min_detectable_net(n) == net

def test_paired_bootstrap_constant_shift_and_determinism():
    old = [0.0, 0.5, 1.0, 0.25] * 20
    b = paired_bootstrap(old, [x + 0.1 for x in old])
    assert (b.mean_diff, b.lo, b.hi) == (pytest.approx(0.1), pytest.approx(0.1), pytest.approx(0.1))
    assert paired_bootstrap(old, old[::-1], seed=3) == paired_bootstrap(old, old[::-1], seed=3)

def test_decide_rule1_needs_answers_then_adopts():
def test_decide_rule2_mrr_only():
def test_decide_rejects_when_correctness_significantly_worse():
def test_decide_keeps_simpler_on_tie():
```

- [ ] **Step 2: 確認測試失敗**，再實作，然後確認通過：`DTEST tests/`。
- [ ] **Step 3: Commit**：`git add eval/acqpod/stats.py tests/eval/test_stats.py`，訊息是 `feat(eval): exact McNemar, paired bootstrap, minimum detectable gain, 5.2 adoption rule`。

---

### Task 13: 題目品質把關與排除名單凍結（5.3，人工關卡，1c 完成）

**Files:**
- Create: `eval/acqpod/quality_gate.py`
- Test: `tests/eval/test_quality_gate.py`
- Results: `eval/results/01-setup/quality-gate/{run1,run2,run3}/…`、`unstable.json`、`exclusion_proposal.json`、`README.md`，以及 `eval/results/01-setup/README.md`
- Frozen: `eval/acqpod/frozen/excluded_questions.json`；`config.json` 加上 `"judge_votes"`

**Interfaces:**
- Consumes: `run.py`、`score.py`、`make_packs`、`readback`、`flagged.json`、`load_config`。
- Produces：
  - `retrieval_differences(ranks_by_run: list[dict[str, int | None]]) -> list[str]`：3 次跑的 hit@5（rank ≤ 5）不一致的 qid。
  - `unstable(verdicts_by_run: list[dict[str, str]]) -> list[str]`：3 次判定不全相同的 qid，排序後回傳。
  - `decide_votes(n_unstable: int) -> int`：≤ 8 時回傳 1，否則回傳 3。
  - `exclusion_proposal(flagged: list[dict], unstable_qids: list[str]) -> list[dict]`：`[{qid, reasons: [...]}]`，同一題兩種原因時合併，依 qid 排序。
  - CLI 子命令：
    - `pack --runs DIR1,DIR2,DIR3`：每次跑各打一包（`qg-run1` 等），**不用快取**，key 是 `"<run>:<qid>"`。
    - `collect --runs …`：讀回 3 包，寫出 `unstable.json`、`exclusion_proposal.json`，並把 `decide_votes` 的建議寫進 README。
    - `freeze`：把使用者確認後的 `exclusion_proposal.json` 寫成 `frozen/excluded_questions.json`，並在 `config.json` 寫 `judge_votes`。

- [ ] **Step 1: 寫失敗的測試**
  - `test_unstable_lists_questions_with_mixed_verdicts`。
  - `test_decide_votes_boundary`：8 → 1，9 → 3。
  - `test_retrieval_differences`：同一題分別是 rank 5、6、5 → 列出該題。
  - `test_exclusion_proposal_merges_reasons`。
- [ ] **Step 2: 確認測試失敗**，再實作，然後確認通過：`DTEST tests/`。
- [ ] **Step 3: 跑 baseline 3 次**
  - 確認沒有 ASR 在跑，Ollama 開著。
  - 對 `i` = 1、2、3 各跑一次：`.\eval\docker_eval.ps1 eval.acqpod.rag.run --collection acqpod_baseline --out eval/results/01-setup/quality-gate/run<i>`，再跑 `.\eval\docker_eval.ps1 eval.acqpod.rag.score --run eval/results/01-setup/quality-gate/run<i>`。
- [ ] **Step 4: 檢查檢索是否穩定**：`retrieval_differences` 應該是空的。不是空的就**停下來查原因**（例如 Qdrant 同分、collection 被改動）並回報，不要繼續。
- [ ] **Step 5: 打包**：`.\eval\docker_eval.ps1 eval.acqpod.quality_gate pack --runs …`。
- [ ] **Step 6: 人工關卡，停下來等使用者**：請使用者對 `qg-run1-01`、`qg-run2-01`、`qg-run3-01` **各開一個全新的 session** 評分，方式同 Task 11 Step 4。
- [ ] **Step 7: 讀回**：跑 `collect`。有缺漏就補評。
- [ ] **Step 8: 人工關卡，停下來等使用者**：請使用者確認 `exclusion_proposal.json`，可以刪掉或加上理由。
- [ ] **Step 9: 凍結**：跑 `freeze`。之後不再改排除名單。
- [ ] **Step 10: 寫 baseline 摘要**
  - 在 `run1` 的 `retrieval.jsonl` 上合併 run1 的判定。
  - 寫 `run1/summary.json` 和 `summary.md`：排除名單以外的題目的 hit@1、hit@3、hit@5、MRR、答案正確率，並標明 n。
  - 寫 `eval/results/01-setup/README.md`，內容是 1a–1c 的結論：
    - turbo 上線、baseline 轉錄的耗時。
    - 證據標註和命中門檻。
    - judge 驗證的結果。
    - 不穩定題數和評分次數。
    - 排除名單和理由。
    - 已知限制：沒有保留測試集、索引只有 27 集所以 hit@k 偏高、judge 一致率是對資料集標籤。
- [ ] **Step 11: 跑全部測試**：`DTEST tests/`，預期全部 passed。
- [ ] **Step 12: Commit**：`git add eval/acqpod/quality_gate.py tests/eval/test_quality_gate.py eval/results/01-setup/ eval/acqpod/frozen/`，訊息是 `feat(eval): question quality gate, freeze the exclusion list before model selection`。
- [ ] **Step 13: 停下來**：回報結果，等使用者確認 1d 的候選名單後，再寫 1d 的計畫。
