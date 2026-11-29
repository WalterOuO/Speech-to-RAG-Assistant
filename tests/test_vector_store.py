"""Tests for the real Qdrant vector store module, run against Qdrant's in-memory mode.

conftest.py replaces `app.db.vector_store` in sys.modules with a MagicMock so other
tests never load models or connect to Qdrant; here we load the real file directly.
"""
import importlib.util
from pathlib import Path

import pytest
from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_qdrant.sparse_embeddings import SparseEmbeddings, SparseVector
from qdrant_client import QdrantClient

_MODULE_PATH = Path(__file__).resolve().parents[1] / "app" / "db" / "vector_store.py"
_spec = importlib.util.spec_from_file_location("_real_vector_store", _MODULE_PATH)
vs_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vs_module)

DIM = 8


class FakeSparseEmbeddings(SparseEmbeddings):
    """Bag-of-words sparse vectors so the test needs no FastEmbed model download."""

    def _encode(self, text):
        counts = {}
        for token in text.lower().split():
            idx = hash(token) % 10_000
            counts[idx] = counts.get(idx, 0) + 1.0
        return SparseVector(indices=list(counts), values=list(counts.values()))

    def embed_documents(self, texts):
        return [self._encode(t) for t in texts]

    def embed_query(self, text):
        return self._encode(text)


@pytest.fixture
def client():
    c = QdrantClient(":memory:")
    yield c
    c.close()


@pytest.fixture
def store(client):
    vs_module.ensure_collection(client, "test_collection", DIM)
    return vs_module.build_vector_store(
        client,
        "test_collection",
        DeterministicFakeEmbedding(size=DIM),
        FakeSparseEmbeddings(),
    )


def test_has_source_audio_after_indexing(client, store):
    store.add_documents([
        Document(page_content="acquired episode about nvidia", metadata={"source_audio": "ep1.wav", "chunk_id": 0}),
    ])

    assert vs_module.has_source_audio("ep1.wav", client=client, collection_name="test_collection") is True
    assert vs_module.has_source_audio("other.wav", client=client, collection_name="test_collection") is False


def test_fetch_chunks_returns_the_asked_ids_of_one_episode(client, store):
    store.add_documents([Document(page_content=f"{src} {i}", metadata={"source_audio": src, "chunk_id": i})
                         for src in ("a.mp3", "b.mp3") for i in range(4)])
    got = vs_module.fetch_chunks("test_collection", "a.mp3", [1, 2, 9], client=client)
    assert sorted(got) == [1, 2]
    assert got[2].page_content == "a.mp3 2" and got[2].metadata["source_audio"] == "a.mp3"


def test_ensure_collection_tolerates_concurrent_creation(client, monkeypatch):
    # web and worker start together: both see "no collection", the other one creates it first
    vs_module.ensure_collection(client, "race_collection", DIM)
    answers = iter([False, True])
    monkeypatch.setattr(client, "collection_exists", lambda name: next(answers))

    vs_module.ensure_collection(client, "race_collection", DIM)  # must not raise


def test_get_vector_store_is_cached_per_collection(client, monkeypatch):
    monkeypatch.setattr(vs_module, "get_client", lambda: client)
    monkeypatch.setattr(vs_module, "get_embeddings", lambda: DeterministicFakeEmbedding(size=DIM))
    monkeypatch.setattr(vs_module, "get_sparse_embeddings", lambda: FakeSparseEmbeddings())
    vs_module.get_vector_store.cache_clear()
    try:
        a = vs_module.get_vector_store("a")
        assert vs_module.get_vector_store("a") is a
        b = vs_module.get_vector_store("b")
        assert b is not a
        assert client.collection_exists("a") and client.collection_exists("b")
    finally:
        vs_module.get_vector_store.cache_clear()


def test_has_source_audio_without_collection(client):
    assert vs_module.has_source_audio("ep1.wav", client=client, collection_name="missing") is False
