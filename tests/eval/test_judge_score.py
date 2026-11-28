import json
import math
from datetime import datetime, timezone

import pytest

from eval.acqpod.judge.budget import UsageLedger
from eval.acqpod.judge.cache import EvalCache, JudgeId, faithfulness_key
from eval.acqpod.judge.score import GENERATION, RETRIEVAL, score_run, summarize

T0 = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
J = JudgeId(model="openai/gpt-oss-120b", ragas_version="0.4.4", temperature=0.0, reasoning_effort="low")
EMB = "BAAI/bge-small-en-v1.5"


def _write_run(run_dir, n=3, answer="an answer"):
    run_dir.mkdir()
    rows = [{"qid": f"q{i:02d}", "question": f"question {i}",
             "contexts": [{"rank": 2, "source": "ep", "chunk_id": 2, "text": f"c{i}b"},
                          {"rank": 1, "source": "ep", "chunk_id": 1, "text": f"c{i}a"}],
             "answer": answer}
            for i in range(1, n + 1)]
    (run_dir / "answers.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return {r["qid"]: f"reference {r['qid']}" for r in rows}


class FakeEvaluate:
    """Scores every metric 0.5, using 1000 tokens and 2 requests per call; records what it was sent."""

    def __init__(self, nan=(), fail_on=None, tokens=1000, ledger=None):
        self.calls, self.nan, self.fail_on, self.tokens, self.ledger = [], set(nan), fail_on, tokens, ledger

    def __call__(self, sample, names):
        self.calls.append((sample, names))
        if self.fail_on and sample["user_input"] == self.fail_on:
            raise RuntimeError("429")
        if self.ledger is not None:
            self.ledger.record("fp", self.tokens, T0)
        replies = {n: [{"reason": f"{n} for {sample['user_input']}"}] for n in names}
        return {n: (math.nan if n in self.nan else 0.5) for n in names}, self.tokens, 2, replies


def _rows(run_dir):
    return [json.loads(l) for l in (run_dir / "ragas.jsonl").read_text(encoding="utf-8").splitlines()]


def _score(run_dir, refs, fn, tmp_path, ledger=None, **kw):
    kw.setdefault("metrics", "all")
    return score_run(run_dir, evaluate_fn=fn, cache=EvalCache(tmp_path / "cache.json"),
                     ledger=ledger or UsageLedger(tmp_path / "usage.json"), fp="fp", judge=J,
                     excluded=kw.pop("excluded", frozenset()), references=refs, now=lambda: T0, **kw)


def test_cache_hit_skips_evaluate(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run)
    first = FakeEvaluate()
    _score(run, refs, first, tmp_path)
    scores = lambda: [{m: r.get(m) for m in ("qid", *RETRIEVAL, *GENERATION)} for r in _rows(run)]
    before = scores()
    second = FakeEvaluate()
    _score(run, refs, second, tmp_path)
    assert first.calls and second.calls == []
    assert scores() == before


def test_retrieval_only_never_scores_generation(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run)
    fn = FakeEvaluate()
    _score(run, refs, fn, tmp_path, metrics="retrieval")
    assert {names for _, names in fn.calls} == {RETRIEVAL}


def test_contexts_are_sent_in_rank_order(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run, n=1)
    fn = FakeEvaluate()
    _score(run, refs, fn, tmp_path)
    sample = fn.calls[0][0]
    assert sample["retrieved_contexts"] == ["c1a", "c1b"]
    assert sample["reference"] == "reference q01" and sample["response"] == "an answer"


def test_excluded_questions_are_never_sent(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run)
    fn = FakeEvaluate()
    _score(run, refs, fn, tmp_path, excluded=frozenset({"q02"}))
    assert all(s["user_input"] != "question 2" for s, _ in fn.calls)
    summary = summarize(run, frozenset({"q02"}))
    assert summary["metrics"]["context_recall"]["n"] == 2
    assert summary["excluded"] == ["q02"]


def test_nan_retried_once_then_recorded_as_failure(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run, n=2, answer="an answer")
    fn = FakeEvaluate(nan={"faithfulness"})
    report = _score(run, refs, fn, tmp_path)
    faith_calls = [s for s, names in fn.calls if names == ("faithfulness",) and s["user_input"] == "question 1"]
    assert len(faith_calls) == 2
    assert report.failures[0] == ("q01", "faithfulness")
    cache = EvalCache(tmp_path / "cache.json")
    assert cache.get(faithfulness_key("question 1", ["c1a", "c1b"], "an answer", J)) is None
    assert "q02" in report.scored


def test_error_stops_run_without_caching_and_rerun_resumes(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run)
    with pytest.raises(RuntimeError, match="429"):
        _score(run, refs, FakeEvaluate(fail_on="question 2"), tmp_path)
    resumed = FakeEvaluate()
    _score(run, refs, resumed, tmp_path)
    assert {s["user_input"] for s, _ in resumed.calls} == {"question 2", "question 3"}


def test_stops_before_batch_when_budget_short(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run)
    ledger = UsageLedger(tmp_path / "usage.json")
    ledger.record("fp", 195_000, T0)
    fn = FakeEvaluate()
    report = _score(run, refs, fn, tmp_path, ledger=ledger, batch_size=5, est_tokens_per_question=15000)
    assert report.stopped_for_budget is True and fn.calls == []


def test_estimate_switches_to_measured_average(tmp_path):
    # 181.5k used: the first question fits the 15k estimate (199.5k), the second would not (200.5k),
    # but after measuring ~1k tokens per question the estimate drops and the run carries on
    run = tmp_path / "run"
    refs = _write_run(run)
    ledger = UsageLedger(tmp_path / "usage.json")
    ledger.record("fp", 181_500, T0)
    fn = FakeEvaluate(tokens=1000, ledger=ledger)
    report = _score(run, refs, fn, tmp_path, ledger=ledger, batch_size=1, est_tokens_per_question=15000,
                    metrics="retrieval")
    assert report.stopped_for_budget is False
    assert report.scored == ["q01", "q02", "q03"]


def test_limit_scores_first_n(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run)
    report = _score(run, refs, FakeEvaluate(), tmp_path, limit=2)
    assert report.scored == ["q01", "q02"]


def test_rows_record_per_group_usage_and_judge_replies(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run, n=1)
    report = _score(run, refs, FakeEvaluate(tokens=700), tmp_path)
    row = _rows(run)[0]
    assert row["usage"] == {"retrieval": {"tokens": 700, "requests": 2, "cached": False},
                            "faithfulness": {"tokens": 700, "requests": 2, "cached": False},
                            "answer_correctness": {"tokens": 700, "requests": 2, "cached": False}}
    assert row["judge_replies"]["context_recall"] == [{"reason": "context_recall for question 1"}]
    assert row["judge_replies"]["answer_correctness"] == [{"reason": "answer_correctness for question 1"}]
    assert report.per_group_tokens == {"retrieval": 700, "faithfulness": 700, "answer_correctness": 700}


def test_cache_hit_keeps_judge_replies_and_original_usage(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run, n=1)
    _score(run, refs, FakeEvaluate(tokens=700), tmp_path)
    _score(run, refs, FakeEvaluate(tokens=700), tmp_path)
    row = _rows(run)[0]
    assert row["usage"]["retrieval"] == {"tokens": 700, "requests": 2, "cached": True}
    assert row["judge_replies"]["context_precision"] == [{"reason": "context_precision for question 1"}]


def test_nan_retry_counts_both_attempts_in_usage(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run, n=1)
    _score(run, refs, FakeEvaluate(nan={"faithfulness"}, tokens=300), tmp_path)
    assert _rows(run)[0]["usage"]["faithfulness"] == {"tokens": 600, "requests": 4, "cached": False}


def _real_evaluate_with(handler, tmp_path):
    import httpx

    from eval.acqpod.judge.score import ragas_evaluate_fn

    class StubEmbeddings:
        pass

    return ragas_evaluate_fn("k", UsageLedger(tmp_path / "usage.json"), "fp", embeddings=StubEmbeddings(),
                             transport=httpx.MockTransport(handler), max_retries=0)


SAMPLE = {"user_input": "q", "retrieved_contexts": ["c"], "response": "a", "reference": "r"}


def test_rate_limit_reaches_the_caller_through_ragas(tmp_path):
    import httpx
    import openai

    fn = _real_evaluate_with(lambda request: httpx.Response(
        429, json={"error": {"message": "Rate limit reached: tokens per day", "type": "tokens"}}), tmp_path)
    with pytest.raises(openai.RateLimitError):
        fn(SAMPLE, ("faithfulness",))


def test_network_error_reaches_the_caller_through_ragas(tmp_path):
    import httpx
    import openai

    def down(request):
        raise httpx.ConnectError("network down", request=request)

    with pytest.raises((openai.APIConnectionError, httpx.HTTPError)):
        _real_evaluate_with(down, tmp_path)(SAMPLE, ("faithfulness",))


def test_empty_answer_is_flagged_and_never_sent(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run, n=1, answer="  ")
    fn = FakeEvaluate()
    report = _score(run, refs, fn, tmp_path)
    assert [names for _, names in fn.calls] == [RETRIEVAL]
    row = _rows(run)[0]
    assert row["empty_answer"] is True
    assert row["faithfulness"] is None and row["answer_correctness"] is None
    assert set(report.failures) == {("q01", "faithfulness"), ("q01", "answer_correctness")}
    assert summarize(run, frozenset())["empty_answers"] == ["q01"]


def test_second_scorer_is_refused_while_one_holds_the_lock(tmp_path):
    from eval.acqpod.judge.score import ScorerLock

    lock = tmp_path / "score.lock"
    with ScorerLock(lock):
        with pytest.raises(RuntimeError, match="another scorer"):
            with ScorerLock(lock):
                pass
    with ScorerLock(lock):  # released after the first one finished
        pass


class Exhausted(Exception):
    pass


def _rotate(run_dir, refs, evaluators, tmp_path, ledger, **kw):
    return score_run(run_dir, evaluators=evaluators, exhausted_errors=(Exhausted,), metrics="retrieval",
                     cache=EvalCache(tmp_path / "cache.json"), ledger=ledger, judge=J, excluded=frozenset(),
                     references=refs, now=lambda: T0, **kw)


def test_rotates_to_next_key_when_budget_short(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run)
    ledger = UsageLedger(tmp_path / "usage.json")
    ledger.record("fp1", 195_000, T0)
    fn1, fn2 = FakeEvaluate(), FakeEvaluate()
    report = _rotate(run, refs, [("fp1", fn1), ("fp2", fn2)], tmp_path, ledger)
    assert fn1.calls == [] and len(fn2.calls) == 3
    assert report.keys_used == ["fp2"] and report.stopped_for_budget is False


def test_rate_limited_key_is_dropped_and_the_question_retried_on_the_next(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run)
    ledger = UsageLedger(tmp_path / "usage.json")

    class LimitedAt2(FakeEvaluate):
        def __call__(self, sample, names):
            if sample["user_input"] == "question 2":
                raise Exhausted("429 tokens per day")
            return super().__call__(sample, names)

    fn1, fn2 = LimitedAt2(), FakeEvaluate()
    report = _rotate(run, refs, [("fp1", fn1), ("fp2", fn2)], tmp_path, ledger)
    assert report.scored == ["q01", "q02", "q03"]
    assert {s["user_input"] for s, _ in fn2.calls} == {"question 2", "question 3"}
    assert report.keys_used == ["fp1", "fp2"] and report.exhausted_keys == ["fp1"]


def test_stops_when_every_key_is_short(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run)
    ledger = UsageLedger(tmp_path / "usage.json")
    ledger.record("fp1", 195_000, T0)

    class AlwaysLimited(FakeEvaluate):
        def __call__(self, sample, names):
            raise Exhausted("429")

    report = _rotate(run, refs, [("fp1", FakeEvaluate()), ("fp2", AlwaysLimited())], tmp_path, ledger)
    assert report.stopped_for_budget is True and report.scored == []


def test_generation_metrics_are_scored_separately(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run, n=1)
    fn = FakeEvaluate()
    _score(run, refs, fn, tmp_path)
    assert [names for _, names in fn.calls] == [RETRIEVAL, ("faithfulness",), ("answer_correctness",)]
    assert set(GENERATION) == {"faithfulness", "answer_correctness"}
