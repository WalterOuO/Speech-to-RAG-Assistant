# Speech-to-RAG Assistant

A fully local speech RAG system: upload a podcast episode, it is transcribed and indexed in the background, and
you ask questions in natural language and get answers that cite the chunks they came from. Everything runs on
one machine with one RTX 5060 (8 GB); no audio, transcript or question leaves it.

The point of the project is not only the system but how it was improved: every change was measured on a
frozen benchmark (70 questions over 27 episodes of the *Acquired* podcast) and adopted only if a paired
bootstrap showed a real gain.

| | |
|---|---|
| **System** | FastAPI + Streamlit, Celery + Redis background jobs, faster-whisper ASR, Qdrant hybrid search, bge-reranker on CPU, `qwen3:8b` on Ollama |
| **Evaluation** | ASR metrics (WER, proper-noun recall) and four RAGAS metrics judged by `gpt-oss-120b`; paired bootstrap with 95% confidence intervals; 3-fold check by episode |
| **Result** | Transcript optimisation (ASR_opt) gave no measurable gain, so the baseline transcript stays. Retrieval optimisation chose **V4**: Context Precision 64.6% → 79.0% (+14.5 percentage points, significant), refusals 7 → 3 |

---

## How it works

```text
Upload (asynchronous)
  Streamlit :8501 ── POST /upload ──▶ FastAPI :8002 ──▶ Redis queue ──▶ Celery worker (GPU)
                                         │ returns "processing" at once      │
                                         │                                   ├─ faster-whisper large-v3-turbo (VAD segments, batch 16)
  GET /status/{filename} ◀── SQLite ─────┘                                   ├─ per-episode summary written by qwen3:8b
                                                                             ├─ sentence chunks ≤ 400 chars, prefixed with episode name + summary
                                                                             └─ dense (bge-small-en-v1.5) + sparse (BM25) vectors ──▶ Qdrant :6333

Question (synchronous)
  Streamlit ── POST /ask ──▶ FastAPI ──▶ Qdrant hybrid search (dense + BM25, RRF), 20 candidates
                                     ──▶ bge-reranker-base on CPU, keep 5
                                     ──▶ each hit with 1 neighbouring chunk on each side
                                     ──▶ qwen3:8b on Ollama :11434, answers only from the context
                                     ──▶ answer + sources (file name, chunk index),
                                         or "The answer cannot be found in the documents."
```

Five containers run under Docker Compose: `frontend`, `web`, `worker`, `redis`, `qdrant`; Ollama runs on the
Windows host and is shared through `host.docker.internal`.

### Design: from constraints to settings

The architecture was derived step by step from the constraints, not picked up front.

1. **Who must not wait.** Asking is synchronous (the user is watching); uploading is background work that may
   take minutes. So all heavy work goes to the upload path, and when both happen at once, asking may get
   slower but never queues behind an upload.
2. **Hardware budget.** The 8 GB card leaves about 7.4–7.8 GB after Windows; WSL2 gives Docker about 15.8 GB
   of the host's 32 GB. When VRAM runs out, the NVIDIA driver spills to system RAM: no OOM, but slower.
3. **Choose models inside the budget.** ASR: three leaderboard candidates were measured on our own audio;
   `whisper-large-v3-turbo` had the lowest WER (11.78%), the best proper-noun recall and the smallest VRAM
   peak. LLM: `qwen3:8b` Q4_K_M (5.23 GB) is the largest model that takes turns with turbo on 8 GB.
   Embedding: `bge-small-en-v1.5`, since the data is English.
4. **Measure, then place.**

   | Component | Measured peak | Grows with input? | Runs on |
   |---|---|---|---|
   | qwen3:8b (Q4) | 5.77 GiB VRAM | no | GPU |
   | turbo (ASR) | ~2.3 GB VRAM resident, 2.6–3.2 GB while transcribing; RAM 0.2 GB + 1.06 GB per audio hour | RAM, linearly | GPU |
   | bge-reranker-base | ~1.6 GB RAM, 1.32 s per question | no | CPU |
   | bge-small embedding | asking: ~0.6 GB RAM (web, CPU); indexing: ~0.3 GB VRAM (worker, GPU) | no | CPU / GPU |
   | BM25 (FastEmbed) | under 1 MiB RAM | no | CPU |

   turbo + qwen do not fit in 8 GB together. When an upload and a question overlap, 1.6–2.0 GB spills and the
   question is 5–7× slower, which is the trade-off accepted in step 1. The turbo RAM slope had to be measured:
   the estimate was 0.23 GB per hour, the real value 1.06 GB.
5. **Split the paths.** Celery + Redis so an upload returns at once; worker concurrency 1 because the card
   holds one turbo; web and worker in separate containers because their resource profiles differ; Qdrant in
   server mode because both processes read and write the same index.

### Deployment limits

Set once V4 was chosen, from the measurements above (all applied in `docker-compose.yml` and `app/config.py`):

- **Uploads:** at most 4.5 hours (the longest benchmark episode is 4.29 h) and 600 MB (4.5 h at 256 kbps mp3
  or 16 kHz mono wav is about 518 MB). Both are checked: a 600 MB 128 kbps mp3 is about 10 hours.
- **Container memory:** worker 7G (0.2 + 1.06 × 4.5 ≈ 5.0 GB), web 3G (reranker), frontend 3G (a 600 MB
  upload peaks at 2,395 MiB in Streamlit), qdrant 1G, redis 512M. Total 14.5G, inside the WSL2 budget.

---

## Evaluation

**Data.** The Kaggle dataset *Acquired Podcast Transcripts and RAG Evaluation*: 80 questions from 27 episodes,
whose audio (75.5 hours) was downloaded from the RSS feed. 10 questions were excluded (ambiguous, more than one
answer, or answer not in the transcript) before any result was seen, leaving 70 scored questions.

**Metrics.**
- ASR: WER against the reference transcripts (ads and intros removed after manual review), and proper-noun
  recall, because users ask about names.
- RAG: RAGAS Context Recall, Context Precision, Faithfulness and Answer Correctness. The judge is
  `openai/gpt-oss-120b` on Groq, a different and much larger model than the one being judged, at
  temperature 0. This is the only external API in the project, and it is used only for evaluation.

**Deciding what counts as progress.** Each comparison is a paired bootstrap over per-question differences
(10,000 resamples, 95% interval; resampling whole episodes when comparing against the baseline). A change is
significant only if the whole interval is above zero. With 70 questions, differences smaller than about
±9 percentage points cannot be detected. A 3-fold split by episode checks whether a gain holds across
different episodes. Adoption rules were written into the spec before running the experiments.

**One layer at a time.**

| Stage | What changed | Outcome |
|---|---|---|
| baseline | turbo ASR → 1000-char chunks → hybrid top 5 → qwen3:8b | reference point |
| ASR_opt | transcription prompt with proper nouns, LLM spelling correction, ad removal | proper-noun gains under 0.5% of occurrences, no retrieval gain → keep the baseline transcript |
| retrieval_opt | sentence chunks, episode name, per-episode summary, reranker, neighbour window | V4 chosen |

| Version | Context Recall | Context Precision | Faithfulness | Answer Correctness | Refusals |
|---|---|---|---|---|---|
| baseline | 81.7% | 64.6% | 81.2% | 59.0% | 7 |
| V1 (sentence chunks, episode name, window) | 79.8% | 69.1% | 80.5% | 58.2% | 7 |
| V2 (V1 + reranker) | 88.3% | 72.1% | 81.7% | 61.0% | 5 |
| V3 (V1 + summary) | 76.7% | 70.5% | 75.1% | 56.7% | 11 |
| **V4 (V1 + reranker + summary)** | 86.0% | **79.0%** | **84.6%** | **62.9%** | **3** |

- V4 is the only version significantly better than the baseline: Context Precision +14.5 percentage points
  [+4.3, +23.3], and better in all three folds.
- The reranker is the only feature with a significant effect on its own (Context Recall +8.6 points over V1).
- The cost of V4: the summary adds qwen calls at upload (about 4 of the 5 minutes for a 96-minute episode),
  and the reranker adds about 1.3 s per question.

The full write-up, including every rejected idea, is in `docs/acqpod-experiment-findings.md`.

---

## Development method

Spec-driven and test-driven: each step started from a spec that fixed the metrics and adoption rules, then a
plan of tasks with explicit interfaces, then tests written to fail first. A branch-wide review followed each
step. Every experiment result is committed; generation uses temperature 0 and a fixed seed.

The test suite (309 tests, 78% line coverage of `app/` and `eval/` on 2026-12-01) covers the API, chunking,
reranking, summaries, Celery tasks, the Compose limits and the evaluation code. Heavy models are mocked and
Qdrant runs in memory, so no GPU or server is needed. GitHub Actions (`.github/workflows/cicd.yml`) runs a
syntax check and the suite with coverage on every push and pull request to `main`, then builds the Docker
image.

---

## Running it

### Requirements
- Docker with the NVIDIA runtime (the worker reserves the GPU)
- Ollama on the host with `qwen3:8b` pulled

### Configure
Create `.env` from `.env.example`:

```env
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_BACKEND_URL=redis://redis:6379/0
OLLAMA_HOST=http://host.docker.internal:11434
HF_TOKEN=your_huggingface_token
STREAMLIT_BACKEND_URL=http://web:8002
QDRANT_URL=http://qdrant:6333
```

The defaults in `app/config.py` are the V4 settings. The main knobs:

```env
ASR_MODEL=large-v3-turbo
CHUNK_STRATEGY=sentences   # or "chars"
CHUNK_SIZE=400             # max characters per chunk (re-index after changing)
EPISODE_HEADER=true        # prefix every chunk with the episode name
EPISODE_SUMMARY=true       # also a per-episode summary, written by the LLM at upload
RAG_CANDIDATES=20          # hits fetched before reranking
RERANK_MODEL=BAAI/bge-reranker-base   # empty string turns reranking off
RAG_TOP_K=5                # chunks passed to the LLM
RAG_WINDOW=1               # neighbouring chunks returned on each side of a hit
OLLAMA_MODEL=qwen3:8b
OLLAMA_NUM_CTX=8192
MAX_UPLOAD_MB=600
MAX_AUDIO_HOURS=4.5
```

### Start

```bash
docker compose up -d --build
```

- Frontend: http://localhost:8501
- API: http://localhost:8002 (`POST /upload`, `GET /status/{filename}`, `POST /ask`)
- Qdrant dashboard: http://localhost:6333/dashboard

### Tests

```powershell
docker run --rm -v "${PWD}:/src" -w /src --entrypoint bash rag-demo-worker `
  -c "pip install -q pytest -r eval/requirements.txt; python -m pytest tests/ -p no:cacheprovider"
```

On a plain Python 3.11 environment with `requirements.txt` installed, `pytest tests/` works as well.
Platform notes (Windows, WSL2, GPU in Docker) are in `docs/environment-reference.md`.

---

## Repository layout

```text
app/
  api/            FastAPI routes: /upload, /status, /ask
  services/       ASR, chunking, summary, rerank, RAG pipeline, prompts
  tasks/          Celery task: transcribe → summarise → chunk → index
  db/             Qdrant vector store and SQLite status database
  config.py       all settings and their defaults
eval/
  acqpod/         benchmark: dataset and exclusions, ASR metrics and variants,
                  retrieval variants, RAGAS judging on Groq, bootstrap statistics
  results/        per-stage reports
tests/            unit tests for app/ and eval/
docs/
  acqpod-experiment-findings.md   every experiment, result and decision
  evaluation-statistics.md        the statistics behind the comparisons
  environment-reference.md        how to run things on this machine
frontend.py       Streamlit UI
docker-compose.yml
```
