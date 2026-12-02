import json

import pytest

from app.config import Settings
from eval.acqpod.retrieval.variants import VARIANTS, apply_variant, load_fixed_summaries, load_or_make_summaries


# the product defaults before step 4 (baseline and data_opt were indexed and queried with these)
BASELINE = {"CHUNK_STRATEGY": "chars", "CHUNK_SIZE": 1000, "CHUNK_OVERLAP": 20, "CHUNK_OVERLAP_SENTENCES": 0,
            "EPISODE_HEADER": False, "EPISODE_SUMMARY": False, "RAG_WINDOW": 0, "RAG_CANDIDATES": 20,
            "RERANK_MODEL": "", "RAG_TOP_K": 5}


def test_baseline_is_the_original_product_settings():
    assert VARIANTS["baseline"] == BASELINE


def test_v1_is_sentences_header_window():
    assert VARIANTS["v1"] == BASELINE | {"CHUNK_STRATEGY": "sentences", "CHUNK_SIZE": 400,
                                         "EPISODE_HEADER": True, "RAG_WINDOW": 1}


def test_every_variant_sets_every_retrieval_setting():
    # product defaults change (Task 8), so a variant that left a setting out would silently pick it up
    for name, overrides in VARIANTS.items():
        assert set(overrides) == set(BASELINE), name


def test_no_variant_means_baseline():
    s = Settings(_env_file=None)
    s.CHUNK_STRATEGY, s.RERANK_MODEL = "sentences", "m"
    assert apply_variant(None, s) == BASELINE
    assert s.CHUNK_STRATEGY == "chars" and s.RERANK_MODEL == ""


def test_v2_v3_v4_add_their_strategies_to_v1():
    assert VARIANTS["v2"] == VARIANTS["v1"] | {"RERANK_MODEL": "BAAI/bge-reranker-base"}
    assert VARIANTS["v3"] == VARIANTS["v1"] | {"EPISODE_SUMMARY": True}
    assert VARIANTS["v4"] == VARIANTS["v1"] | {"RERANK_MODEL": "BAAI/bge-reranker-base", "EPISODE_SUMMARY": True}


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


def test_fixed_summaries_ignore_the_transcript_and_never_write(tmp_path):
    path = tmp_path / "s.json"
    load_or_make_summaries({"a": "baseline text.", "b": "y."}, path, lambda p: "Base.")
    before = path.read_text(encoding="utf-8")
    assert load_fixed_summaries(path, ["a", "b"]) == {"a": "Base.", "b": "Base."}
    assert path.read_text(encoding="utf-8") == before


def test_fixed_summaries_refuse_a_missing_episode(tmp_path):
    path = tmp_path / "s.json"
    load_or_make_summaries({"a": "x."}, path, lambda p: "S.")
    with pytest.raises(KeyError, match="b"):
        load_fixed_summaries(path, ["a", "b"])
