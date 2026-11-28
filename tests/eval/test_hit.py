import json

import pytest

from eval.acqpod.rag.hit import Span, coverage, first_hit_rank, load_evidence, retrieval_summary


def span(qid, file_name, group, text):
    return Span(qid, file_name, group, text, 0, len(text))


def test_coverage_counts_span_tokens_found_in_chunk():
    assert coverage("Hedy Lamarr escaped to Paris in 1937",
                    "so she escaped to Paris in 1937, disguised") == pytest.approx(5 / 7)


def test_coverage_respects_multiplicity_and_normalization():
    assert coverage("the the the", "the") == pytest.approx(1 / 3)
    assert coverage("Hedy‘s plan", "hedys PLAN.") == 1.0


def test_first_hit_rank_needs_every_group():
    a, b = [span("q1", "ep", 0, "alpha beta gamma")], [span("q1", "ep", 1, "delta epsilon zeta")]
    got = [("ep", "alpha beta gamma"), ("ep", "noise"), ("ep", "delta epsilon zeta")]
    assert first_hit_rank([a, b], got, 0.5) == 3


def test_first_hit_rank_any_alternative_in_group_counts():
    group = [span("q1", "ep", 0, "alpha beta gamma"), span("q1", "ep", 0, "delta epsilon zeta")]
    got = [("ep", "noise"), ("ep", "delta epsilon zeta")]
    assert first_hit_rank([group], got, 0.5) == 2


def test_first_hit_rank_requires_same_episode():
    groups = [[span("q1", "ep", 0, "alpha beta gamma")]]
    assert first_hit_rank(groups, [("other", "alpha beta gamma")], 0.5) is None


def test_first_hit_rank_below_threshold_is_miss():
    groups = [[span("q1", "ep", 0, "one two three four five")]]
    assert first_hit_rank(groups, [("ep", "one two")], 0.5) is None  # coverage 0.4


def test_first_hit_rank_rejects_question_without_evidence():
    with pytest.raises(ValueError):
        first_hit_rank([], [("ep", "text")], 0.5)


def test_retrieval_summary():
    s = retrieval_summary({"a": 1, "b": 3, "c": None, "d": 2})
    assert s == {"n": 4, "hit@1": 0.25, "hit@3": 0.75, "hit@5": 0.75,
                 "mrr": pytest.approx((1 + 1 / 3 + 0 + 0.5) / 4)}


def test_load_evidence_groups_spans_by_question_and_group(tmp_path):
    rows = [Span("q01", "ep", 0, "a", 0, 1), Span("q02", "ep", 0, "c", 4, 5),
            Span("q01", "ep", 1, "b", 2, 3), Span("q01", "ep", 0, "a2", 6, 8)]
    p = tmp_path / "evidence.jsonl"
    p.write_text("".join(json.dumps(r.__dict__) + "\n" for r in rows), encoding="utf-8")
    ev = load_evidence(p)
    assert [[s.text for s in g] for g in ev["q01"]] == [["a", "a2"], ["b"]]
    assert [[s.text for s in g] for g in ev["q02"]] == [["c"]]
