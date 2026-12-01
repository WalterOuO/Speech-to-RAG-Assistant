# Environment Reference (Windows 11 with Smart App Control)

The single reference for this machine's environment: setup, Smart App Control blocks, Docker and GPU
use, and dataset quirks. Look here first for any environment problem; handoff notes only point here.
(Renamed from `environment-setup.md` on 2026-11-28.)

All commands are PowerShell, run from the repo root.

Last verified on this machine: 2026-11-28 (unit tests in Docker, Docker stack with the GPU worker,
turbo ASR smoke test); 2026-11-27 (interpreters, `.venv`). If something here turns out to be wrong, or you learn a new environment
fact, fix this file in the same change, so it stays the trusted reference.

## 1. Local Python environment (unit tests)

- **Base interpreter:** a uv-managed CPython 3.11. It is marked externally managed (PEP 668), so do not
  pip-install into it directly. Locate it with `uv python find --system 3.11`.
- **Project venv:** `.venv`, created with `--system-site-packages` so it reuses the packages already
  installed in the base interpreter and only adds what is missing (e.g. `langchain-qdrant`,
  `qdrant-client`, `fastembed`). `.venv` is git- and docker-ignored.

```powershell
$base = uv python find --system 3.11
& $base -m venv --system-site-packages .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run the unit tests (no Qdrant server, Ollama, models or GPU needed: the vector store module is tested
against Qdrant's in-memory mode and everything heavy is mocked in `tests/conftest.py`).

**Since 2026-11-28 SAC blocks the local run** (section 2), so run the tests in Docker with the worker
image and the repo mounted (verified 2026-11-28, 92 passed). The image has no pytest or the eval-only
packages (jiwer), so install them first; `-p no:cacheprovider` keeps `.pytest_cache` out of the mounted
repo:

```powershell
docker run --rm -v "${PWD}:/src" -w /src --entrypoint bash rag-demo-worker `
  -c "pip install -q pytest -r eval/requirements.txt; python -m pytest tests/ -p no:cacheprovider"
```

The local command, for when SAC lets it through again:

```powershell
.venv\Scripts\python.exe -m pytest tests/
```

**Pitfall: bare `python` is the wrong interpreter.** `python` on PATH resolves to a uv-managed CPython
**3.15** shim (`~\.local\bin\python.exe`) that has none of the project packages (`import fastapi` fails).
Always call `.venv\Scripts\python.exe` explicitly for anything that imports project code. The bare 3.15
interpreter is fine only for stdlib-only scripts.

## 2. Smart App Control (SAC)

SAC can block unsigned native extension files (`.pyd`) from PyPI wheels, regardless of whether pip, uv
or conda installed them; this shows up as a Windows security popup ("...無法確認...發佈者..."). It is not
caused by uv, and running Python from `.venv` is not blocked.

- Earlier runs (Chroma + reranker era) triggered one block per test run:
  `pandas\_libs\ops.cp311-win_amd64.pyd`, an optional import of scikit-learn. Tests still passed.
- Since the Qdrant switch, a full test run recorded **no** SAC blocks (checked 2026-11-27).
- **SAC now also blocks stdlib extension modules** of the uv-managed CPython, even ones that loaded
  before: `unicodedata.pyd` (2026-11-27, when `.venv` imported jiwer) and `_sqlite3.pyd` (2026-11-28,
  `ImportError: DLL load failed while importing _sqlite3: 應用程式控制原則已封鎖此檔案。`, which breaks
  `tests/conftest.py`). So unit tests, benchmark and scoring scripts all run **in Docker** (section 1
  and section 3, "GPU in Docker").

- **GPU on native Windows is blocked by SAC** (checked 2026-11-27). The CUDA build of torch
  (`torch==2.12.0+cu130` in `.venv`) fails on `torch\lib\c10.dll`, and ctranslate2 (needed by
  faster-whisper) fails on `ctranslate2\_ext.cp311-win_amd64.pyd`. Only the CPU torch in the base
  interpreter loads. Run GPU work in Docker instead (section 3, "GPU in Docker").

To see exactly which files SAC blocked:

```powershell
Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-CodeIntegrity/Operational'; Id=3077} -MaxEvents 20 |
  Select-Object TimeCreated, Message
```

## 3. Full stack with Docker (end-to-end)

Requirements: Docker Desktop running, and Ollama on the host (`http://localhost:11434`) with the model
in `OLLAMA_MODEL` pulled (default `qwen3:8b`; `ollama pull qwen3:8b`). Containers reach it through
`host.docker.internal`.

```powershell
docker compose -p rag-demo up -d --build redis qdrant web worker   # add `frontend` for the Streamlit UI
```

**Always pass `-p rag-demo`, especially from a git worktree.** Without it the project name is the folder
name (e.g. `speech-rag-start-plan`), which creates new empty volumes (`<folder>_qdrant_data`,
`<folder>_hf_cache`) and collides with the fixed `container_name`s. A rebuilt `rag-demo-worker` image
carries the dependencies of the branch it was built from: since the faster-whisper switch it has no
`openai-whisper`, so code that still does `import whisper` (e.g. an unmerged main checkout) cannot run on
it.

Startup order: `web` and `worker` wait until the `qdrant` healthcheck (`/readyz`) is healthy. The first
start downloads the embedding and BM25 models into the `hf_cache` volume; poll until ready:

```powershell
Invoke-RestMethod http://localhost:8002/status          # wait for ready = True
```

Smoke test (upload → faster-whisper turbo on the GPU → Qdrant → ask → dedup; verified 2026-11-28: the
60 s clip completes in about 15 s including model load, the answer is `1937`):

The smoke clip `eval/datasets/smoke/qualcomm_60s.mp3` is 60 s cut from `acqpod/audio/qualcomm.mp3`
(from 10:00). It is not committed; recreate it with
`docker run --rm -v "${PWD}\eval\datasets:/d" --entrypoint ffmpeg rag-demo-worker -v error -y -ss 600 -t 60 -i /d/acqpod/audio/qualcomm.mp3 -c:a libmp3lame -q:a 4 /d/smoke/qualcomm_60s.mp3`.
It covers Hedy Lamarr escaping to Paris in 1937 disguised as a maid.

```powershell
curl.exe -s -X POST -F "file=@eval/datasets/smoke/qualcomm_60s.mp3" http://localhost:8002/speech/upload
Invoke-RestMethod http://localhost:8002/speech/status/qualcomm_60s.mp3      # until "completed"
Invoke-RestMethod -Method Post http://localhost:6333/collections/speech_rag_collection/points/count `
  -ContentType 'application/json' -Body '{"exact":true}'                      # > 0 points
Invoke-RestMethod -Method Post http://localhost:8002/rag/ask -ContentType 'application/json' `
  -Body '{"question":"In what year did she disguise herself as a maid and escape to Paris?"}'  # 1937 + sources
curl.exe -s -X POST -F "file=@eval/datasets/smoke/qualcomm_60s.mp3" http://localhost:8002/speech/upload
# -> "Audio already uploaded and indexed."
```

Silent audio: `eval/datasets/smoke/silence_10s.wav` (also not committed) is made with
`docker run --rm -v "${PWD}\eval\datasets:/d" --entrypoint ffmpeg rag-demo-worker -v error -y -f lavfi -i anullsrc=r=16000:cl=mono -t 10 /d/smoke/silence_10s.wav`.
Uploading it ends `completed` and adds no points (turbo returns an empty transcript).

Ports: backend `8002`, frontend `8501`, Qdrant REST + dashboard `6333` (`/dashboard`).
Qdrant data lives in the `qdrant_data` volume; `docker compose down` keeps it, `docker compose down -v`
deletes it (and the model cache).

### Retrieval defaults (retrieval_opt = V4)
Since 2026-11-30 the `app/config.py` defaults are the step 4 choice V4: `CHUNK_STRATEGY=sentences`,
`CHUNK_SIZE=400`, `CHUNK_OVERLAP_SENTENCES=0`, `EPISODE_HEADER=true`, `EPISODE_SUMMARY=true`,
`RAG_WINDOW=1`, `RAG_CANDIDATES=20`, `RERANK_MODEL=BAAI/bge-reranker-base`, `RAG_TOP_K=5`. The
pre-step-4 values are `BASELINE` in `eval/acqpod/retrieval/variants.py`; set them in `.env` to go back.

- **Re-index after a chunking change.** Points already in `speech_rag_collection` keep the chunking they
  were uploaded with, and upload dedup ("Audio already uploaded and indexed.", which checks Qdrant for
  points with that `source_audio`) stops a re-upload. Delete the collection (or that episode's points),
  then upload again.
- **Uploads call Ollama.** With `EPISODE_SUMMARY` the worker asks `OLLAMA_MODEL` for a one-paragraph
  episode summary before indexing (one call per 2,500 words plus one merge). If that fails (Ollama down),
  the upload ends `failed: ...` and nothing is indexed; upload it again once Ollama is up.
- **The reranker runs in the `web` container on CPU**, loaded on the first question into the
  `hf_cache` volume (about 1.1 GB download). Measured 2026-11-30 in a throwaway `rag-demo-web`
  container loading embedding + BM25 + reranker, one question with 20 candidates:
  - memory: limit 1.5G is OOM-killed (exit 137) on a 512-token rerank; with 2.5G or 3G the cgroup peak
    is about 1.6 GB. Compose sets the web limit to **3G** (room for two questions at once).
  - CPU time per question (6 threads): 1.5–1.8 s for typical ~1,200-character windows, about 5 s when
    every candidate hits the 512-token cut.
- **Worker RAM grows with audio length, not file size** (measured 2026-11-30, `transcribe()` only, no
  summary): anon peak ≈ 0.2 GB + 1.06 GB per hour of audio (2 h → 2.3 GB, 6 h → 6.6 GB). A 6G limit held
  only about 5 h with almost no headroom; a 6 h file would be OOM-killed. The longest eval episode,
  `amazoncom.mp3` (4.29 h), transcribed fine under a 7G limit (anon peak 5.1 GB).
- **Upload limits (applied 2026-12-01)**: `/speech/upload` streams the body to disk in 1 MB chunks and
  rejects files over `MAX_UPLOAD_MB=600` (413) or audio over `MAX_AUDIO_HOURS=4.5` (413, duration read
  with PyAV), and unreadable audio (400); rejected files are deleted. Streamlit's own cap is
  `.streamlit/config.toml` `maxUploadSize = 600` (its default is 200). Both count a MB as 1024 × 1024
  bytes (Streamlit 1.60's starlette upload route multiplies by 1024 × 1024). Compose limits: redis 512M,
  qdrant 1G, web 3G, worker 7G, frontend 3G = 14.5G of WSL2's ~15.8 GB.
- **Frontend RAM is about 4× the uploaded file** (measured 2026-12-01, Streamlit 1.60, real upload then
  「開始上傳」): 599.7 MiB file → anon peak 2,395 MiB under a 3G limit, no OOM (2G would be killed).
  Streamlit's upload route reads the whole file into memory (`await upload.read()`), and requests copies it
  again to build the multipart body. The file stays in the session's memory after the upload.
- **Qdrant RAM is mostly page cache** (measured 2026-12-01, 282 product points + ~73k eval points, 455 MB
  on disk): anon 134 MiB; mmap page cache fills the rest of the 1G limit and is reclaimed
  (`memory.events` max 9,349, oom_kill 0).
- **Measuring Streamlit without a browser**: drive the websocket protocol with `streamlit.proto`
  (BackMsg `rerun_script` / `file_urls_request`, then PUT the file to the returned `upload_url`, then a
  rerun with the uploader's `file_uploader_state_value` and the button's `trigger_value`). Run the probe
  Streamlit with `STREAMLIT_SERVER_ENABLE_XSRF_PROTECTION=false`. PowerShell 5.1 strips the double quotes
  inside `docker exec ... sh -c '...'`, so put sampler scripts in a mounted file instead.
- **Questions during an upload get slow, but nothing crashes** (measured 2026-11-30, 4 runs, test
  container doing turbo then summary, questions via `/rag/ask`): no OOM; Ollama always reports qwen 100% on
  the GPU, yet Windows' `\GPU Adapter Memory(*)\Shared Usage` climbs from ~70 MB to 1.6-2.0 GB while
  dedicated usage sits near 7.8 of 8.15 GB, i.e. the driver spills GPU memory into system RAM. A question
  mid-transcription took 6.2 s in one run and 33.3 s in another (idle: 5.8 s cold, 3.3 s warm); a question
  mid-summary took 24-33 s (it waits for the running summary call, 20-40 s each, then runs ~3x slower).
  Summary calls take 20-40 s after a transcription vs 1-5 s with turbo merely loaded. Turbo holds ~2.3 GB
  after transcribing. Watch both counters with
  `Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage','\GPU Adapter Memory(*)\Shared Usage'`. Ollama runs natively on Windows, so
  its RAM (about 125 MB with qwen3:8b fully on the GPU, 5.77 GiB VRAM at `num_ctx=8192`) is not inside the
  WSL2 VM, whose default cap is half the host RAM (~15.8 GB here; no `.wslconfig`). Details:
  `docs/acqpod-experiment-findings.md`, 「記憶體實測：Ollama 和 worker」.
- **Evaluation never uses the product defaults.** `eval.acqpod.build_index` and `eval.acqpod.rag.run`
  apply `--variant` (`baseline`, `v1`..`v4`), and no `--variant` means `baseline`; every variant sets
  every retrieval setting, so the baseline and data_opt numbers stay reproducible.

### GPU in Docker
Hardware: RTX 5060 8GB (Blackwell, compute capability 12.0), host driver 610.88 (CUDA 13.3). Docker
has the `nvidia` runtime, so `docker run --gpus all ...` exposes the GPU (verified 2026-11-27).

- The built image's torch is `2.12.0+cu130` and runs on the GPU. Its CUDA 13 libraries live under
  `site-packages/nvidia/cu13/lib`.
- **The worker requests the GPU** (compose `deploy.resources.reservations.devices`, memory limit 7G) and
  runs Celery with `--concurrency=1`, so two uploads never transcribe on the GPU at the same time. The
  product ASR is faster-whisper `large-v3-turbo` (cuda, float16, batched, batch 16, English), settings
  `ASR_*` in `app/config.py`.
- faster-whisper's ctranslate2 4.9.1 is built against **CUDA 12**, so the image also installs
  `nvidia-cublas-cu12` and `nvidia-cudnn-cu12` (9.x) from `requirements.txt`; the Dockerfile puts their
  `site-packages/nvidia/{cublas,cudnn}/lib` directories on `LD_LIBRARY_PATH`. If you ever see
  `libcublas.so.12 is not found`, check that path against the real `site-packages` location.
- **Known limit: turbo and Ollama share the 8GB.** The worker loads turbo (about 5.3 GB) on its first
  transcription and keeps it loaded until the container restarts. With turbo and `qwen3:8b` both loaded,
  device memory is about 7.8 of 8.1 GB; asking right after an upload still worked (2026-11-28, 19 s), but
  transcribing and answering at the same moment can run out of memory. The product does not enforce
  taking turns. If Ollama fails or crawls, `docker compose -p rag-demo restart worker` frees turbo.
- **The dense embedding runs on the GPU in the worker.** `get_embeddings()` builds
  `HuggingFaceEmbeddings` without a device, and sentence-transformers picks `cuda:0` whenever torch sees a
  GPU. So indexing (worker) embeds on the GPU, about 0.3 GB torch peak plus a CUDA context, while asking
  (web, no GPU) embeds on the CPU, about 0.6 GB RAM. Measured 2026-12-01; details in the findings section
  「embedding 和 BM25 實測」. Pass `model_kwargs={"device": "cpu"}` if the worker must stay off the GPU.
- For one-off GPU jobs (evaluation ASR), first `ollama stop qwen3:8b` and
  `docker compose -p rag-demo stop worker`; before generating answers with Ollama, make sure no ASR runs.
- **GPU memory numbers are device-wide.** `torch.cuda.mem_get_info()` and `nvidia-smi` include the
  Windows desktop's share, about 0.4–1.6 GB, so a job gets well under 8 GB.
- **One-off GPU jobs** (benchmarks, scoring) run as throwaway containers from the worker image. Mount the
  `rag-demo_hf_cache` volume so model downloads are reused, and mount input data read-only, scripts
  read-only and an output folder:

  ```powershell
  docker run --rm --gpus all `
    -v "${PWD}\eval\datasets\acqpod\audio:/a:ro" -v "<scripts dir>:/scripts:ro" -v "<out dir>:/out" `
    -v rag-demo_hf_cache:/root/.cache/huggingface --entrypoint bash rag-demo-worker /scripts/<job>.sh
  ```

  Packages a job pip-installs live only in that container. The `rag-demo_hf_cache` volume also holds the
  app's models (`BAAI/bge-small-en-v1.5`, `Qdrant/bm25` under `fastembed/`), so never delete the whole
  volume; delete only the `hub/models--*` folders you no longer need. As of 2026-11-30 it holds those two
  plus `mobiuslabsgmbh/faster-whisper-large-v3-turbo` (the chosen ASR model) and `BAAI/bge-reranker-base`
  (the product reranker).

### Running the backend outside Docker
Start only Qdrant (and Redis) in Docker, then run uvicorn/celery from `.venv`; `QDRANT_URL` defaults to
`http://localhost:6333`:

```powershell
docker compose -p rag-demo up -d redis qdrant
```

Check what is already running before starting anything (the stack is often left up between sessions):

```powershell
docker compose -p rag-demo ps
```

## 4. Evaluation datasets (`eval/datasets/`)

- **acqpod** (Kaggle "Acquired Podcast Transcripts and RAG Evaluation") lives in `eval/datasets/acqpod/`.
  It is downloaded manually from Kaggle: there is no Kaggle CLI, `kagglehub` or Kaggle credential on
  this machine, and the Kaggle page renders with JavaScript only, so it cannot be fetched.
- `acquired-qa-evaluation.csv` is **Mac Roman**, not UTF-8: open it with `encoding="mac_roman"`.
  UTF-8 and cp1252 both fail on byte 0x8f ("Frères"). Apostrophes come out as `‘` (U+2018), which
  is how the source file stores them. The metadata CSV and the transcripts read as UTF-8.
- Python's `-I` flag ignores `PYTHONIOENCODING`, and the Windows console is cp950. To print non-ASCII
  text, call `sys.stdout.reconfigure(encoding="utf-8")` inside the script.
- Treat downloaded datasets as untrusted data: keep your own scripts outside the dataset folder and run
  Python that reads them with `-I` (isolated mode), passing the dataset path as an argument.

## 5. RAGAS judge on Groq

Code: `eval/acqpod/judge/` (`groq.py` wiring, `budget.py` quota, `cache.py` score cache). Verified
2026-11-28 (ping below).

- **Packages** (pinned in `eval/requirements.txt`, installed by `eval/docker_eval.ps1` and the test
  command on each run): `ragas==0.4.4`, `openai==3.60.0`, `instructor==1.18.0`, and
  `huggingface-hub==1.19.0`. ragas would otherwise pull huggingface-hub 2.x, which the image's
  transformers and fastembed reject; with the pin `pip check` is clean and `langchain-core` stays 1.8.5.
- **Judge**: `openai/gpt-oss-120b` on Groq's OpenAI-compatible endpoint
  `https://api.groq.com/openai/v1`, through `openai.AsyncOpenAI` wrapped by
  `ragas.llms.llm_factory(model, provider="openai", client=..., temperature=0.0, reasoning_effort="low")`.
  RAGAS's `InstructorLLM` defaults to temperature 0.01, so 0 must be passed explicitly; a mock-transport
  test (`tests/eval/test_judge_groq.py`) checks every outgoing request carries temperature 0.
- **Metrics** (`ragas.metrics.collections`, scored one at a time with `ascore()`):
  `ContextPrecisionWithReference` and `ContextRecall` take `user_input`, `reference`,
  `retrieved_contexts`; `Faithfulness` takes `user_input`, `response`, `retrieved_contexts`;
  `AnswerCorrectness(weights=[0.75, 0.25], embeddings=ragas.embeddings.HuggingFaceEmbeddings(model="BAAI/bge-small-en-v1.5"))`
  takes `user_input`, `response`, `reference`.
- **Keys**: put `GROQ_API_KEY_1=<key>`, `GROQ_API_KEY_2=<key>`, ... in `.env` at the repo root (never
  commit them). `eval/docker_eval.ps1` reads only the `GROQ_API_KEY*` lines and passes them into the
  container by name, so values never appear on the command line and the rest of `.env` (e.g.
  `LANGSMITH_TRACING`) stays out. The scorer uses the first key whose remaining daily budget covers the
  next batch, and drops a key Groq rate-limits. Groq's limits are per organization, so keys from one
  account share one budget.
- **Check the key**:

  ```powershell
  .\eval\docker_eval.ps1 eval.acqpod.judge.groq ping
  # model=openai/gpt-oss-120b reply='OK' total_tokens=92 key=<12-char fingerprint>
  ```

  Without a key it prints how to set it and exits 2.
- **Limits**: Groq free tier for this model (official table, 2026-11-28; the account's console page is
  authoritative): 30 requests/min, 8K tokens/min, 1K requests/day, 200K tokens/day.
- **Send one request at a time.** The legacy `ragas.evaluate()` sends 16 concurrent requests by
  default, which hits the 8K tokens/min limit within a second, so it is not used. Pacing and usage
  live in httpx hooks on the judge's client (`GroqMeter`); per-key daily usage is in
  `eval/results/groq_usage.json`, keyed by key fingerprint and UTC date.
- Run in batches, checking the remaining daily budget for the current key before each batch, so a run
  never hits the daily limit halfway through (spec 5.4).
- No Anthropic API calls anywhere in the evaluation.
