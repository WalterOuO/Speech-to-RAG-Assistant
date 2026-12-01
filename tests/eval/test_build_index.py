import pytest
from qdrant_client import QdrantClient, models

from eval.acqpod.build_index import index_episodes, load_transcripts, prepare_collection


def test_index_episodes_passes_each_episodes_summary():
    calls = []

    def index_fn(text, filename, collection, summary=None):
        calls.append((text, filename, collection, summary))
        return len(text)

    counts = index_episodes({"a": "xx", "b": "yyy"}, "col", index_fn, summaries={"a": "S."})
    assert counts == {"a": 2, "b": 3}
    assert calls == [("xx", "a.mp3", "col", "S."), ("yyy", "b.mp3", "col", None)]


@pytest.fixture
def client():
    c = QdrantClient(":memory:")
    yield c
    c.close()


def _make(client, name, points=0):
    # conftest mocks app.db.vector_store, so build the collection directly
    client.create_collection(name, vectors_config=models.VectorParams(size=2, distance=models.Distance.COSINE))
    if points:
        client.upsert(name, [models.PointStruct(id=i, vector=[1.0, 0.0]) for i in range(points)])


def test_load_transcripts_lists_every_missing_episode(tmp_path):
    (tmp_path / "a.txt").write_text("A", encoding="utf-8")
    with pytest.raises(FileNotFoundError) as exc:
        load_transcripts(tmp_path, ["a", "b", "c"])
    assert "b" in str(exc.value) and "c" in str(exc.value)
    assert load_transcripts(tmp_path, ["a"]) == {"a": "A"}


def test_prepare_collection_refuses_non_empty_without_recreate(client):
    _make(client, "acqpod_baseline", points=1)
    with pytest.raises(ValueError, match="already has 1 points; pass --recreate"):
        prepare_collection(client, "acqpod_baseline", recreate=False)
    assert client.count("acqpod_baseline").count == 1


def test_prepare_collection_recreate_deletes(client):
    _make(client, "acqpod_baseline", points=1)
    prepare_collection(client, "acqpod_baseline", recreate=True)
    assert not client.collection_exists("acqpod_baseline")


def test_prepare_collection_accepts_missing_or_empty(client):
    prepare_collection(client, "missing", recreate=False)
    _make(client, "empty")
    prepare_collection(client, "empty", recreate=False)
    assert client.collection_exists("empty")
