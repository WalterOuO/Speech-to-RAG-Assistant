import json
import threading

import pytest

from eval.acqpod.judge.budget import UsageLedger
from eval.acqpod.judge.cache import EvalCache
from eval.acqpod.judge.groq import PAID_KEY_ENV, load_api_keys, load_paid_key
from eval.acqpod.judge.score import score_run
from eval.acqpod.judge.score_paid import score_run_paid

from test_judge_score import EMB, J, T0, FakeEvaluate, _rows, _write_run


def _paid(run_dir, refs, workers, tmp_path, cache=None, **kw):
    return score_run_paid(run_dir, metrics=kw.pop("metrics", "all"), evaluators=workers,
                          cache=cache or EvalCache(tmp_path / "cache.json"), judge=J,
                          excluded=kw.pop("excluded", frozenset()), references=refs, now=lambda: T0,
                          embedding_model=EMB, **kw)


def test_paid_key_is_not_in_the_free_rotation():
    env = {"GROQ_API_KEY_1": "free1", "GROQ_API_KEY_8": "free8", PAID_KEY_ENV: "paid"}
    assert load_api_keys(env) == ["free1", "free8"]
    assert load_paid_key(env) == "paid"
    assert load_paid_key({"GROQ_API_KEY_1": "free1"}) is None


def test_same_rows_as_the_free_scorer(tmp_path):
    free_run, paid_run = tmp_path / "free", tmp_path / "paid"
    refs = _write_run(free_run, n=6)
    _write_run(paid_run, n=6)
    for run in (free_run, paid_run):  # one empty answer: never judged, flagged apart
        rows = [json.loads(l) for l in (run / "answers.jsonl").read_text(encoding="utf-8").splitlines()]
        rows[2]["answer"] = " "
        (run / "answers.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    score_run(free_run, metrics="all", evaluate_fn=FakeEvaluate(), fp="fp",
              cache=EvalCache(tmp_path / "free_cache.json"), ledger=UsageLedger(tmp_path / "usage.json"),
              judge=J, excluded=frozenset({"q05"}), references=refs, now=lambda: T0, embedding_model=EMB)
    report = _paid(paid_run, refs, [FakeEvaluate(), FakeEvaluate(), FakeEvaluate()], tmp_path,
                   excluded=frozenset({"q05"}))
    assert _rows(paid_run) == _rows(free_run)
    assert sorted(report.scored) == ["q01", "q02", "q03", "q04", "q06"]
    assert (paid_run / "ragas_meta.json").read_text() == (free_run / "ragas_meta.json").read_text()


class _MeetEvaluate(FakeEvaluate):
    """Every call waits until `parties` calls are in flight at once; times out if run one at a time."""

    def __init__(self, barrier):
        super().__init__()
        self.barrier = barrier

    def __call__(self, sample, names):
        self.barrier.wait()
        return super().__call__(sample, names)


def test_workers_judge_questions_concurrently(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run, n=4)
    barrier = threading.Barrier(4, timeout=10)
    workers = [_MeetEvaluate(barrier) for _ in range(4)]
    report = _paid(run, refs, workers, tmp_path, metrics="retrieval")
    assert sorted(report.scored) == ["q01", "q02", "q03", "q04"] and not report.failures
    assert all(len(w.calls) == 1 for w in workers)


def test_cache_is_shared_with_the_free_scorer(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run)
    cache_path = tmp_path / "cache.json"
    score_run(run, metrics="all", evaluate_fn=FakeEvaluate(), fp="fp", cache=EvalCache(cache_path),
              ledger=UsageLedger(tmp_path / "usage.json"), judge=J, excluded=frozenset(), references=refs,
              now=lambda: T0, embedding_model=EMB)
    worker = FakeEvaluate()
    report = _paid(run, refs, [worker], tmp_path, cache=EvalCache(cache_path))
    assert worker.calls == [] and report.tokens == 0


class _CachedEvaluate(FakeEvaluate):
    """Also reports the token breakdown: 1000 tokens = 800 prompt (600 of them cached) + 200 completion."""

    def __call__(self, sample, names):
        out = super().__call__(sample, names)
        return (*out, {"prompt_tokens": 800, "completion_tokens": 200, "cached_tokens": 600})


@pytest.mark.parametrize("scorer", ["free", "paid"])
def test_groq_cached_tokens_are_recorded_per_group_and_run(tmp_path, scorer):
    run = tmp_path / "run"
    refs = _write_run(run, n=2)
    cache = EvalCache(tmp_path / "cache.json")
    common = dict(metrics="all", cache=cache, judge=J, excluded=frozenset(), references=refs, now=lambda: T0,
                  embedding_model=EMB)
    if scorer == "free":
        report = score_run(run, evaluate_fn=_CachedEvaluate(), fp="fp", ledger=UsageLedger(tmp_path / "u.json"),
                           **common)
    else:
        report = score_run_paid(run, evaluators=[_CachedEvaluate()], **common)
    rows = _rows(run)
    assert all(r["usage"][g] | {"cached": None} == {"tokens": 1000, "requests": 2, "prompt_tokens": 800,
                                                    "completion_tokens": 200, "cached_tokens": 600, "cached": None}
               for r in rows for g in ("retrieval", "faithfulness", "answer_correctness"))
    assert (report.tokens, report.prompt_tokens, report.completion_tokens, report.cached_tokens) == (
        2 * 3 * 1000, 2 * 3 * 800, 2 * 3 * 200, 2 * 3 * 600)
    # a later cache hit replays the stored usage, including the Groq cache figures
    if scorer == "paid":
        again = score_run_paid(run, evaluators=[_CachedEvaluate()], **common)
        assert again.cached_tokens == 0
        assert all(r["usage"]["retrieval"]["cached_tokens"] == 600 and r["usage"]["retrieval"]["cached"]
                   for r in _rows(run))


def test_a_judge_error_fails_only_that_group_and_is_not_cached(tmp_path):
    run = tmp_path / "run"
    refs = _write_run(run)
    cache_path = tmp_path / "cache.json"
    report = _paid(run, refs, [FakeEvaluate(fail_on="question 2")], tmp_path, cache=EvalCache(cache_path))
    rows = {r["qid"]: r for r in _rows(run)}
    assert rows["q01"]["context_recall"] == 0.5 and rows["q03"]["answer_correctness"] == 0.5
    assert rows["q02"]["context_recall"] is None and rows["q02"]["answer_correctness"] is None
    assert ("q02", "context_recall") in report.failures
    retry = FakeEvaluate()
    _paid(run, refs, [retry], tmp_path, cache=EvalCache(cache_path))
    assert {s["user_input"] for s, _ in retry.calls} == {"question 2"}
    assert {r["qid"]: r["context_recall"] for r in _rows(run)}["q02"] == 0.5
