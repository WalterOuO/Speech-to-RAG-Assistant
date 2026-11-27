# Speech-to-RAG Assistant

An end-to-end AI pipeline that transforms spoken audio into a searchable knowledge base with grounded, traceable Q&A capabilities.

## 🚀 Project Overview

The **Speech-to-RAG Assistant** is a high-production grade backend system designed to handle the full lifecycle of audio-based knowledge extraction: from raw audio upload to a high-precision Retrieval-Augmented Generation (RAG) interface.

### High-Level Data Flow
```text
[Audio Upload] 
       ↓
[Celery Background Task] → [OpenAI Whisper] → [Text Transcription]
       ↓
[Recursive Text Chunking] → [BGE Dense + BM25 Sparse Embedding] → [Qdrant Vector DB]
       ↓
[User Query] → [Qdrant Hybrid Search (RRF, top 5)] → [Ollama LLM]
       ↓
[Grounded Answer with Source Traceability]
```

---

## 🖥️ Demo Interface

The Streamlit frontend provides an interactive interface for audio upload, 
task status monitoring, and document-based question answering.

Users can:
- Upload audio files for automatic transcription and indexing.
- Monitor background processing status through the dashboard.
- Ask questions and receive grounded answers with source traceability.


## 🏗️ System Architecture

The system is orchestrated via Docker Compose, utilizing a decoupled, event-driven architecture to ensure that computationally expensive AI tasks do not block the API responsiveness.

### Infrastructure Diagram
```text
                         ┌───────────────────────┐
                         │  Streamlit Frontend   │
                         │        :8501          │
                         └───────────┬───────────┘
                                     │ 
                                     │  HTTP REST
                                     ▼
                         ┌───────────────────────┐
                         │   FastAPI Backend     │
                         │        :8002          │
                         └───────────┬───────────┘
                                     │
                      ┌──────────────┴──────────────┐
                      │                             │
                      ▼                             ▼
             ┌─────────────────┐          ┌──────────────────┐
             │ Upload Pipeline │          │   RAG Pipeline   │
             └────────┬────────┘          └────────┬─────────┘
                      │                            │
                      ▼                            ▼
               ┌─────────────┐            ┌─────────────────┐
               │ Redis Broker│            │  Hybrid Search  │
               └──────┬──────┘            │  (Dense + BM25) │
                      │                   └────────┬────────┘
                      ▼                            ▼
               ┌─────────────┐            ┌─────────────────┐
               │ CeleryWorker│            │   Ollama LLM    │
               │   Whisper   │            └─────────────────┘
               │  Embedding  │
               └──────┬──────┘
                      │
                      ▼
               ┌─────────────┐
               │  Vector DB  │
               │   Qdrant    │
               └─────────────┘


               SQLite Status DB
            (Task Status Tracking)
```

### The RAG Pipeline: Engineering Depth
The RAG pipeline is intentionally kept as a clean naive-RAG baseline (no reranking) so it can serve as the reference point for retrieval evaluation:

1.  **Hybrid Search (Qdrant native):**
    *   **Dense Vector Search:** Captures semantic meaning using `BAAI/bge-small-en-v1.5`.
    *   **BM25 Sparse Search:** FastEmbed `Qdrant/bm25` sparse vectors (with Qdrant's IDF modifier) ensure exact term matching for technical jargon or specific names.
    *   **Fusion:** Both searches run inside Qdrant and are fused with Reciprocal Rank Fusion (via `langchain-qdrant`'s `RetrievalMode.HYBRID`); the top 5 fused chunks are passed to the LLM.
2.  **Grounded Generation:**
    *   A strict system prompt forces the LLM to answer **only** based on the provided context.
    *   **Fallback:** If context is insufficient, the system returns a standardized "The answer cannot be found in the documents." message instead of hallucinating.

---

## ✨ Key Features

### 🎙️ Speech Processing Pipeline
*   **Asynchronous Processing:** Audio files (`.wav`, `.mp3`, `.m4a`) are processed in the background via Celery to prevent API timeouts.
*   **Automatic Transcription:** Uses OpenAI Whisper for robust speech-to-text conversion.
*   **Dynamic State Tracking:** Real-time task status (processing $\rightarrow$ completed/failed) is persisted in SQLite.

### 🔍 Advanced RAG Interface
*   **Source Traceability:** Every answer is linked to specific chunks and original filenames, allowing users to verify LLM claims.
*   **Compact Context Window:** Only the top 5 hybrid-search chunks are sent to the LLM, keeping prompts small.

### 💻 Interactive Frontend
*   **Streamlit Dashboard:** A clean UI for file uploads, status monitoring, and an interactive chat interface.
*   **Smart Filename Resolution:** Automatically handles extension matching (e.g., searching for "meeting" will check "meeting.wav", "meeting.mp3", etc.).
*   **System Health Polling:** Frontend polls the `/status` endpoint to ensure the backend is fully loaded before allowing interaction.

---

## 🛠️ Tech Stack

| Layer | Technology | Usage |
| :--- | :--- | :--- |
| **Backend** | FastAPI, Pydantic | High-performance REST API & data validation |
| **Async** | Celery, Redis | Distributed task queue for AI workloads |
| **AI/ML** | Whisper, BGE Embedding, FastEmbed BM25 | STT, Dense and Sparse Vectorization |
| **LLM** | Ollama (Qwen3 8B, thinking disabled) | Local LLM inference |
| **Vector DB** | Qdrant | Persistent vector storage and native hybrid (dense + sparse) search |
| **Database** | SQLite | Task status tracking |
| **Frontend** | Streamlit | Interactive User Interface |
| **DevOps** | Docker, GitHub Actions | Containerization & CI/CD Pipeline |

---

## 🧪 Testing & CI/CD

The project follows rigorous software engineering practices to ensure stability.

### Test Suite
*   **Comprehensive Coverage:** 34 tests across 12 modules covering API endpoints, RAG logic, Celery tasks, and Config.
*   **Advanced Mocking Strategy:** In `tests/conftest.py`, heavy AI models (Whisper, the Qdrant vector store, LLM) are replaced with `MagicMock` during testing to ensure the suite runs in seconds without requiring a GPU. The Qdrant vector store module itself is tested against Qdrant's in-memory mode (`tests/test_vector_store.py`), so no Qdrant server is needed.
*   **Eager Execution:** Celery is configured in `task_always_eager` mode for tests, allowing asynchronous tasks to be tested synchronously.
*   **Run Tests:** `pytest tests/ --cov=app`

### CI/CD Pipeline
Integrated via **GitHub Actions** (`.github/workflows/cicd.yml`):
1.  **Build & Test:** Automatically triggers on push/PR. Spins up a Redis container, runs static analysis (`compileall`), and executes the full test suite with coverage reports.
2.  **Docker Build:** Uses Docker Buildx to verify that the production image builds successfully.
3.  **CD Template:** Ready for deployment via SSH or CD agents upon merging to `main`.

---

## 📁 Project Structure

```text
speech-rag/
├── .github/workflows/    # CI/CD Pipeline definitions
├── app/
│   ├── api/              # API Layer (RAG & Speech endpoints)
│   ├── db/               # Database Clients (Qdrant & SQLite)
│   ├── models/           # Pydantic Schemas
│   ├── services/         # Core Business Logic (RAG, Speech, Prompts)
│   ├── tasks/            # Celery Background Tasks
│   ├── config.py         # Pydantic BaseSettings (Env management)
│   ├── celery_app.py     # Celery Configuration (Dynamic task discovery)
│   └── main.py           # FastAPI Entry point (with Lifespan management)
├── tests/                # Comprehensive Test Suite
├── uploaded_audio/       # Audio repository 
├── transcripts/          # Transcripts generated from Whisper STT service
├── file_status_db/       # Audio processing status for asynchronous celery task
├── frontend.py           # Streamlit Interactive UI
├── Dockerfile            # Multi-purpose AI environment image
└── docker-compose.yml    # Service Orchestration (Web, Worker, Redis, Qdrant, Frontend, optional Ollama)
```

---

## ⚙️ Installation & Setup

### Environment Variables
Create a `.env` file based on `.env.example`:
```env
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_BACKEND_URL=redis://redis:6379/0
OLLAMA_HOST=http://host.docker.internal:11434
HF_TOKEN=your_huggingface_token
STREAMLIT_BACKEND_URL=http://web:8002
QDRANT_URL=http://qdrant:6333
```

Optional retrieval / LLM knobs (defaults in `app/config.py`), useful for evaluation sweeps:
```env
OLLAMA_MODEL=qwen3:8b
OLLAMA_NUM_CTX=8192      # raise together with RAG_TOP_K; Ollama silently truncates longer prompts
OLLAMA_REASONING=false   # qwen3 thinking mode: same answers, much slower
RAG_TOP_K=5              # chunks passed to the LLM
CHUNK_SIZE=1000          # characters per chunk (re-index after changing)
CHUNK_OVERLAP=20
```

### Run with Docker
```bash
docker-compose up -d --build
```

**Service Ports:**
*   **Frontend:** `http://localhost:8501`
*   **Backend API:** `http://localhost:8002`
*   **Qdrant (REST + dashboard):** `http://localhost:6333` (`/dashboard`)

---

## 🌟 Highlights

*   **Resource Optimization:** Implemented `host.docker.internal` networking to share a single Ollama instance across containers, saving ~3.5GB of VRAM.
*   **Concurrency Handling:** Solved SQLite write-locks in a multi-process environment using a custom `timeout=20` connection strategy.
*   **Boot-up UX:** Integrated FastAPI `lifespan` to handle lazy-loading of heavy ML models, providing a `/status` endpoint for the frontend to poll until the system is "Ready".
*   **Extensibility:** Built a dynamic Celery task registration mechanism that automatically scans the `tasks/` directory, allowing new AI pipelines to be added without modifying core config.
*   **Evaluation-Ready RAG Baseline:** A clean Qdrant-native hybrid-search (dense + BM25 sparse, RRF) pipeline without reranking, serving as the baseline for RAG evaluation.
