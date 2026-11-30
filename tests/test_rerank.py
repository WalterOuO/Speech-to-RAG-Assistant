from unittest.mock import patch

from langchain_core.documents import Document

from app.config import settings
from app.services import rag_service
from app.services.rerank import rerank


def test_rerank_orders_by_score_and_keeps_ties_stable():
    docs = [Document(page_content=t) for t in ("a", "b", "c")]
    seen = []

    def score(pairs):
        seen.extend(pairs)
        return [0.1, 0.9, 0.1]

    out = rerank("q", docs, score)
    assert [d.page_content for d in out] == ["b", "a", "c"]
    assert seen == [("q", "a"), ("q", "b"), ("q", "c")]


def test_rerank_of_nothing():
    assert rerank("q", [], lambda pairs: []) == []


def test_retrieve_reranks_candidates(monkeypatch):
    monkeypatch.setattr(settings, "RERANK_MODEL", "m")
    monkeypatch.setattr(settings, "RAG_WINDOW", 0)
    with patch("app.services.rag_service.get_vector_store") as gvs, \
         patch("app.services.rag_service.get_scorer", return_value=lambda p: list(range(len(p)))) as gs:
        gvs.return_value.similarity_search.return_value = [Document(page_content=str(i)) for i in range(20)]
        out = rag_service.retrieve("q")
    gvs.return_value.similarity_search.assert_called_once_with("q", k=20)
    gs.assert_called_once_with("m")
    assert [d.page_content for d in out] == ["19", "18", "17", "16", "15"]


def test_retrieve_reranks_before_windowing(monkeypatch):
    monkeypatch.setattr(settings, "RERANK_MODEL", "m")
    monkeypatch.setattr(settings, "RAG_WINDOW", 1)
    monkeypatch.setattr(settings, "CHUNK_STRATEGY", "sentences")
    hits = [Document(page_content=str(i)) for i in range(3)]
    with patch("app.services.rag_service.get_vector_store") as gvs, \
         patch("app.services.rag_service.get_scorer", return_value=lambda p: [0, 2, 1]), \
         patch("app.services.rag_service.expand_windows", return_value=["w"]) as ew:
        gvs.return_value.similarity_search.return_value = hits
        rag_service.retrieve("q")
    assert [d.page_content for d in ew.call_args.args[0]] == ["1", "2", "0"]
