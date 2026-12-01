from dataclasses import replace

import pytest

from eval.acqpod.judge.cache import (EvalCache, JudgeId, correctness_key, faithfulness_key,
                                     retrieval_key)

J = JudgeId(model="openai/gpt-oss-120b", ragas_version="0.4.0", temperature=0.0, reasoning_effort="low")
EMB = "BAAI/bge-small-en-v1.5"


def test_keys_stable_for_unicode_and_sensitive_to_context_order():
    q = "What‘s Airbnb’s IPO price?"
    assert retrieval_key(q, ["a", "b"], "ref", J) == retrieval_key(q, ["a", "b"], "ref", J)
    assert retrieval_key(q, ["a", "b"], "ref", J) != retrieval_key(q, ["b", "a"], "ref", J)
    assert faithfulness_key(q, ["a", "b"], "ans", J) != faithfulness_key(q, ["b", "a"], "ans", J)


def test_each_key_changes_with_its_own_inputs():
    keys = lambda j, answer="ans", emb=EMB: (retrieval_key("q", ["c"], "ref", j),
                                              faithfulness_key("q", ["c"], answer, j),
                                              correctness_key("q", answer, "ref", j, emb))
    base = keys(J)
    for changed in (replace(J, ragas_version="0.4.1"), replace(J, reasoning_effort="medium")):
        assert all(a != b for a, b in zip(base, keys(changed)))
    r, f, c = keys(J, answer="other")
    assert r == base[0] and f != base[1] and c != base[2]
    r, f, c = keys(J, emb="other-embedding")
    assert (r, f) == base[:2] and c != base[2]


def test_kinds_do_not_collide():
    assert retrieval_key("q", ["c"], "x", J) != faithfulness_key("q", ["c"], "x", J)


def test_cache_entry_keeps_details(tmp_path):
    path = tmp_path / "eval_cache.json"
    details = {"usage": {"tokens": 900, "requests": 3}, "judge_replies": {"context_recall": [{"reason": "r"}]}}
    EvalCache(path).put("k1", {"context_recall": 1.0}, details=details)
    entry = EvalCache(path).get_entry("k1")
    assert entry["scores"] == {"context_recall": 1.0} and entry["details"] == details
    assert EvalCache(path).get_entry("missing") is None


def test_cache_roundtrip_and_rejects_nan(tmp_path):
    path = tmp_path / "eval_cache.json"
    EvalCache(path).put("k1", {"context_recall": 0.5, "context_precision": 1.0})
    assert EvalCache(path).get("k1") == {"context_recall": 0.5, "context_precision": 1.0}
    assert EvalCache(path).get("missing") is None
    with pytest.raises(ValueError):
        EvalCache(path).put("k2", {"faithfulness": float("nan")})
    assert EvalCache(path).get("k2") is None
