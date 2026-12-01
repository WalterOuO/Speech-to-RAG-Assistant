import os
import sys
import tempfile
import shutil
from unittest.mock import MagicMock
import pytest
from fastapi.testclient import TestClient

# 1. Setup temporary directories before any 'app' modules are imported
# This ensures that SQLite and file writes don't clutter the project root during tests
tmp_dir = tempfile.mkdtemp()
os.environ["UPLOAD_AUDIO_DIR"] = os.path.join(tmp_dir, "uploads")
os.environ["TRANSCRIPT_DIR"] = os.path.join(tmp_dir, "transcripts")
os.environ["DB_PATH"] = os.path.join(tmp_dir, "status.db")

# 2. Inject Fakes into sys.modules to prevent heavy model loading at import time
# ---------------------------------------------------------------------------

# Fake Qdrant vector store / LLM module (test_vector_store.py loads the real file directly)
fake_vector_store = MagicMock()
fake_llm = MagicMock()

mock_vector_store_module = MagicMock()
mock_vector_store_module.get_vector_store.return_value = fake_vector_store
mock_vector_store_module.get_llm.return_value = fake_llm
mock_vector_store_module.has_source_audio.return_value = False

sys.modules["app.db.vector_store"] = mock_vector_store_module

# Fake faster-whisper (no GPU or model download in tests)
mock_faster_whisper = MagicMock()
sys.modules["faster_whisper"] = mock_faster_whisper

# ---------------------------------------------------------------------------

# Now we can safely import app modules
from app.main import app
from app.celery_app import celery

# 3. Configure Celery Eager Mode
# Tasks will run synchronously and return results immediately
celery.conf.task_always_eager = True
celery.conf.task_eager_propagates = True

@pytest.fixture(scope="session", autouse=True)
def cleanup_tmp_dir():
    yield
    shutil.rmtree(tmp_dir, ignore_errors=True)

@pytest.fixture(autouse=True)
def no_real_reranker(monkeypatch):
    """The product default reranks with a 1.1 GB cross-encoder; a test that reaches it without patching
    get_scorer (or turning RERANK_MODEL off) would download and load it."""
    def refuse(model):
        raise AssertionError(f"test loaded the real reranker {model!r}; patch get_scorer or set RERANK_MODEL=''")
    monkeypatch.setattr("app.services.rag_service.get_scorer", refuse)


@pytest.fixture
def client():
    """FastAPI TestClient fixture"""
    with TestClient(app) as c:
        yield c

@pytest.fixture
def fake_vs():
    return fake_vector_store

@pytest.fixture
def fake_llm_obj():
    return fake_llm
