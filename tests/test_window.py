from unittest.mock import patch

import pytest
from langchain_core.documents import Document

from app.services.rag_service import expand_windows


def _doc(src, i, header="Episode: e\n"):
    meta = {"source_audio": src, "chunk_id": i, "body": f"b{i} ", "header": header}
    return Document(page_content=header + f"b{i} ", metadata=meta)


STORE = {("e.mp3", i): _doc("e.mp3", i) for i in range(6)} | {("f.mp3", 0): _doc("f.mp3", 0)}


def fetch(src, ids):
    return {i: STORE[(src, i)] for i in ids if (src, i) in STORE}


def test_window_joins_neighbours_once_with_one_header():
    [d] = expand_windows([_doc("e.mp3", 3)], k=1, window=1, fetch=fetch)
    assert d.page_content == "Episode: e\nb2 b3 b4 "
    assert d.metadata["window"] == [2, 4] and d.metadata["chunk_id"] == 3


def test_window_clips_at_episode_edges():
    [a, b] = expand_windows([_doc("e.mp3", 0), _doc("f.mp3", 0)], k=2, window=1, fetch=fetch)
    assert a.page_content == "Episode: e\nb0 b1 " and a.metadata["window"] == [0, 1]
    assert b.page_content == "Episode: e\nb0 " and b.metadata["window"] == [0, 0]


def test_overlapping_windows_are_skipped():
    hits = [_doc("e.mp3", 3), _doc("e.mp3", 4), _doc("e.mp3", 0)]
    out = expand_windows(hits, k=2, window=1, fetch=fetch)
    assert [d.metadata["chunk_id"] for d in out] == [3, 0]


def test_same_ids_in_other_episodes_do_not_overlap():
    out = expand_windows([_doc("e.mp3", 0), _doc("f.mp3", 0)], k=2, window=1, fetch=fetch)
    assert [d.metadata["source_audio"] for d in out] == ["e.mp3", "f.mp3"]


@pytest.mark.parametrize("strategy, overlap", [("chars", 0), ("sentences", 1)])
def test_window_refuses_chunks_that_overlap(monkeypatch, strategy, overlap):
    from app.config import settings
    from app.services import rag_service
    monkeypatch.setattr(settings, "RAG_WINDOW", 1)
    monkeypatch.setattr(settings, "CHUNK_STRATEGY", strategy)
    monkeypatch.setattr(settings, "CHUNK_OVERLAP_SENTENCES", overlap)
    with patch("app.services.rag_service.get_vector_store"), pytest.raises(ValueError, match="RAG_WINDOW"):
        rag_service.retrieve("q")


def test_chunks_without_header_metadata_use_page_content():
    plain = {i: Document(page_content=f"p{i} ", metadata={"source_audio": "g.mp3", "chunk_id": i})
             for i in range(3)}
    [d] = expand_windows([plain[1]], k=1, window=1, fetch=lambda src, ids: {i: plain[i] for i in ids if i in plain})
    assert d.page_content == "p0 p1 p2 "
