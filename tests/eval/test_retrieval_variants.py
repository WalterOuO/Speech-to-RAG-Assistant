import json

import pytest

from app.config import Settings
from eval.acqpod.retrieval.variants import VARIANTS, apply_variant, load_or_make_summaries


def test_v1_is_sentences_header_window():
    assert VARIANTS["v1"] == {"CHUNK_STRATEGY": "sentences", "CHUNK_SIZE": 400, "CHUNK_OVERLAP_SENTENCES": 0,
                              "EPISODE_HEADER": True, "RAG_WINDOW": 1}


def test_v2_v3_v4_add_their_strategies_to_v1():
    assert VARIANTS["v2"] == VARIANTS["v1"] | {"RERANK_MODEL": "BAAI/bge-reranker-base"}
    assert VARIANTS["v3"] == VARIANTS["v1"] | {"EPISODE_SUMMARY": True}
    assert VARIANTS["v4"] == VARIANTS["v2"] | VARIANTS["v3"]


def test_apply_variant_sets_and_reports():
    s = Settings()
    applied = apply_variant("v3", s)
    assert s.CHUNK_STRATEGY == "sentences" and s.EPISODE_SUMMARY and s.EPISODE_HEADER and s.RAG_WINDOW == 1
    assert applied == VARIANTS["v3"]


def test_unknown_variant():
    with pytest.raises(KeyError):
        apply_variant("v9", Settings())


def test_summaries_are_cached(tmp_path):
    calls = []

    def llm(prompt):
        calls.append(prompt)
        return "S."

    path = tmp_path / "s.json"
    assert load_or_make_summaries({"a": "x."}, path, llm) == {"a": "S."}
    n = len(calls)
    assert load_or_make_summaries({"a": "x.", "b": "y."}, path, llm) == {"a": "S.", "b": "S."}
    assert len(calls) == 2 * n
    assert set(json.loads(path.read_text(encoding="utf-8"))) == {"a", "b"}


def test_changed_transcript_gets_a_new_summary(tmp_path):
    path = tmp_path / "s.json"
    load_or_make_summaries({"a": "old text."}, path, lambda p: "Old.")
    assert load_or_make_summaries({"a": "new text."}, path, lambda p: "New.") == {"a": "New."}
