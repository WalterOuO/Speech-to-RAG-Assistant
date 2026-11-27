# Handoff Summary

## Top‑level layout

/
├─ app/                     # FastAPI application code
│   ├─ __init__.py
│   ├─ main.py              # entry point, CORS, health, lifespan
│   ├─ api/
│   │   ├─ __init__.py
│   │   ├─ rag.py           # RAG query endpoints
│   │   └─ speech.py        # audio‑upload & transcription dispatch
│   ├─ db/
│   │   ├─ vector_store.py  # Qdrant hybrid vector store (dense + BM25 sparse) + LLM client
│   │   └─ status_db.py     # SQLite task-status store
│   ├─ services/
│   │   ├─ __init__.py
│   │   ├─ rag_service.py   # retrieval / generation logic
│   │   └─ speech_service.py# audio handling helpers
│   └─ tasks/
│       └─ speech_tasks.py  # Celery task that runs transcription
│
├─ docs/
│   ├─ agents/
│   │   ├─ domain.md                # single‑context layout description
│   │   ├─ issue‑tracker.md         # local markdown issue‑tracker spec
│   │   └─ triage‑labels.md         # canonical triage vocabulary
│   ├─ adr/                         # Architecture Decision Records (empty or minimal)
│   └─ environment-reference.md     # environment reference: setup, SAC, Docker/GPU, dataset quirks
│
├─ .scratch/               # **Local markdown issue tracker** – one sub‑folder per feature/issue
│
├─ frontend.py              # Streamlit UI that talks to the FastAPI back‑end
│
├─ tests/
│   └─ test_frontend.py      # basic sanity / integration tests for the UI
│
├─ CLAUDE.md                 # Repo‑level agent skill declarations (issue‑tracker, triage‑labels, domain)
├─ HANDOFF.md                # Handoff markdown for next session
├─ eval/                     # Sample audio files, corresponding transcripts, and ground‑truth QA JSONs used for evaluating the RAG and speech pipelines.
├─ skills-lock.json          # lock‑file for installed Claude skills
└─ .git/ …                 # standard Git metadata (not shown in tree)

## Repository Overview
- FastAPI backend providing RAG and optional speech‑to‑text endpoints.
- Vector store powered by Qdrant server (`app/db/vector_store.py`); retrieval is Qdrant-native hybrid search (dense `bge-small-en-v1.5` + FastEmbed BM25 sparse, RRF fusion, top 5). No reranker: this is the clean naive-RAG baseline for evaluation on the acqpod dataset.
- Streamlit UI (`frontend.py`) for uploading audio, issuing queries, and displaying results.
- Local markdown issue tracker under `.scratch/`.
- Triage label vocabulary defined in `docs/agents/triage-labels.md`.
- Single‑context domain documentation (`docs/agents/domain.md`).

## Core Components (MVP)
1. **FastAPI app** (`app/main.py`, `app/api/rag.py`).
2. **Hybrid retrieval & generation** (`app/services/rag_service.py`, English prompt in `app/services/prompt.py`).
3. **Qdrant vector store** (`app/db/vector_store.py`, `qdrant` service in `docker-compose.yml`).
4. **Streamlit front‑end** (`frontend.py`).


## Optional / Swappable Parts
- Speech transcription pipeline (`app/tasks/speech_tasks.py`, `app/services/speech_service.py`).
- Celery + Redis for async work.
- Vector store access is isolated in `app/db/vector_store.py` (`get_vector_store`, `get_llm`, `has_source_audio`).
- UI can be swapped for any web framework.

## Suggested Next Steps
- Design the RAG evaluation on the acqpod dataset (Acquired Podcast Transcripts and RAG Evaluation, Kaggle), plus ASR validation on a small subset of its audio.
- Add a text ingestion path (transcripts → chunks → Qdrant) for evaluation, bypassing Whisper.
- Add observability (metrics, tracing).
- Update `CLAUDE.md` with any changes to issue‑tracker or domain layout.

## Open Design Questions (from the grill)
1. **Functional requirements** – covered in the “Core Components” list.
2. **Component classification** – see the table above.
3. **Scalability & deployment** – see analysis in the previous assistant message.

---
*Generated for the next session to continue design discussions or further development.*
