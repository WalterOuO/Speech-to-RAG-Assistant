# Environment Setup (Windows 11 with Smart App Control)

All commands are PowerShell, run from the repo root.

Last verified on this machine: 2026-11-27 (interpreters, `.venv`, Docker stack). If something here turns
out to be wrong, fix this file in the same change, so it stays the trusted reference.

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
against Qdrant's in-memory mode and everything heavy is mocked in `tests/conftest.py`):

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
docker compose up -d --build redis qdrant web worker   # add `frontend` for the Streamlit UI
```

Startup order: `web` and `worker` wait until the `qdrant` healthcheck (`/readyz`) is healthy. The first
start downloads the embedding and BM25 models into the `hf_cache` volume; poll until ready:

```powershell
Invoke-RestMethod http://localhost:8002/status          # wait for ready = True
```

Smoke test (upload → Whisper → Qdrant → ask → dedup):

```powershell
curl.exe -s -X POST -F "file=@eval/datasets/audio/tariff_usacanada.m4a" http://localhost:8002/speech/upload
Invoke-RestMethod http://localhost:8002/speech/status/tariff_usacanada.m4a      # until "completed"
Invoke-RestMethod -Method Post http://localhost:6333/collections/speech_rag_collection/points/count `
  -ContentType 'application/json' -Body '{"exact":true}'                          # > 0 points
Invoke-RestMethod -Method Post http://localhost:8002/rag/ask -ContentType 'application/json' `
  -Body '{"question":"What tariff rate did Trump impose on imported cars and parts?"}'  # answer + sources
curl.exe -s -X POST -F "file=@eval/datasets/audio/tariff_usacanada.m4a" http://localhost:8002/speech/upload
# -> "Audio already uploaded and indexed."
```

Ports: backend `8002`, frontend `8501`, Qdrant REST + dashboard `6333` (`/dashboard`).
Qdrant data lives in the `qdrant_data` volume; `docker compose down` keeps it, `docker compose down -v`
deletes it (and the model cache).

### GPU in Docker
Hardware: RTX 5060 8GB (Blackwell, compute capability 12.0), host driver 610.88 (CUDA 13.3). Docker
has the `nvidia` runtime, so `docker run --gpus all ...` exposes the GPU (verified 2026-11-27).

- The built image's torch is `2.12.0+cu130` and runs on the GPU. The compose services do **not**
  request a GPU yet, so the worker currently runs Whisper on CPU.
- faster-whisper is not in the image. Its ctranslate2 4.9.1 is built against **CUDA 12** and fails with
  `libcublas.so.12 is not found` until you install `nvidia-cublas-cu12` and `nvidia-cudnn-cu12==9.*` and
  put their `site-packages/nvidia/{cublas,cudnn}/lib` directories on `LD_LIBRARY_PATH`. With that,
  `WhisperModel(..., device="cuda", compute_type="float16")` works.
- Ollama (`qwen3:8b`) uses the same 8GB of GPU memory, so run ASR and LLM jobs one after the other.

### Running the backend outside Docker
Start only Qdrant (and Redis) in Docker, then run uvicorn/celery from `.venv`; `QDRANT_URL` defaults to
`http://localhost:6333`:

```powershell
docker compose up -d redis qdrant
```

Check what is already running before starting anything (the stack is often left up between sessions):

```powershell
docker compose ps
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
- The dataset has no audio. Audio for ASR checks has to be fetched separately.
