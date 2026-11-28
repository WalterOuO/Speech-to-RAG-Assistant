import json

import pytest

from eval.acqpod.judge.budget import UsageLedger
from eval.acqpod.judge.cache import EvalCache
from eval.acqpod.judge.refusal_fix import fix_row, fix_run
from eval.acqpod.judge.score import score_run
from eval.acqpod.judge.score_paid import score_run_paid

from test_judge_score import EMB, J, T0, _rows, _write_run


def _row(ac, response_statements, reference_statements=("The answer is 7000.",)):
    return {"qid": "q28", "context_recall": 0.0, "answer_correctness": ac,
            "judge_replies": {"answer_correctness": [{"statements": list(response_statements)},
                                                     {"statements": list(reference_statements)},
                                                     {"TP": [], "FP": [], "FN": []}]}}


def test_no_response_statements_scores_factuality_zero():
    row = fix_row(_row(0.879, []))
    assert row["answer_correctness"] == pytest.approx(0.129)  # only the 0.25 similarity part is left
    assert row["answer_correctness_ragas"] == 0.879
    assert row["answer_correctness_fix"] == "no_response_statements"


def test_answers_with_statements_are_left_alone():
    row = _row(0.117, ["The answer cannot be found in the documents."])
    assert fix_row(dict(row)) == row


def test_both_sides_without_statements_are_left_alone():
    row = _row(0.9, [], reference_statements=[])
    assert fix_row(dict(row)) == row


def test_fixing_twice_gives_the_same_row():
    once = fix_row(_row(0.879, []))
    assert fix_row(json.loads(json.dumps(once))) == once


def test_missing_score_or_replies_are_left_alone():
    assert fix_row({"qid": "q01", "answer_correctness": 0.5, "judge_replies": {}})["answer_correctness"] == 0.5
    row = _row(None, [])
    assert fix_row(dict(row)) == row


class _NoStatementsEvaluate:
    """Answer Correctness with RAGAS's empty-response replies: factuality assumed 1.0, similarity 0.5."""

    def __call__(self, sample, names):
        replies = {n: [{"statements": []}, {"statements": ["ref"]}] for n in names}
        return {n: (0.875 if n == "answer_correctness" else 0.5) for n in names}, 10, 1, replies


@pytest.mark.parametrize("scorer", ["free", "paid"])
def test_scorers_write_fixed_rows_and_cache_the_raw_score(tmp_path, scorer):
    run = tmp_path / "run"
    refs = _write_run(run, n=2)
    cache = EvalCache(tmp_path / "cache.json")
    common = dict(metrics="all", cache=cache, judge=J, excluded=frozenset(), references=refs, now=lambda: T0,
                  embedding_model=EMB)
    if scorer == "free":
        score_run(run, evaluate_fn=_NoStatementsEvaluate(), fp="fp", ledger=UsageLedger(tmp_path / "u.json"), **common)
    else:
        score_run_paid(run, evaluators=[_NoStatementsEvaluate()], **common)
    rows = _rows(run)
    assert all(r["answer_correctness"] == pytest.approx(0.125) for r in rows)
    assert all(r["answer_correctness_ragas"] == 0.875 for r in rows)
    stored = json.loads((tmp_path / "cache.json").read_text(encoding="utf-8"))
    assert sorted(e["scores"].get("answer_correctness") for e in stored.values()
                  if "answer_correctness" in e["scores"]) == [0.875, 0.875]


def test_fix_run_rewrites_rows_and_summary(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    rows = [_row(0.879, []), {**_row(0.6, ["x"]), "qid": "q29"}]
    (run / "ragas.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    fixed = fix_run(run, excluded=frozenset())
    assert fixed == ["q28"]
    by_qid = {r["qid"]: r for r in _rows(run)}
    assert by_qid["q28"]["answer_correctness"] == pytest.approx(0.129)
    assert by_qid["q29"]["answer_correctness"] == 0.6
    summary = json.loads((run / "ragas.json").read_text(encoding="utf-8"))
    assert summary["metrics"]["answer_correctness"]["mean"] == pytest.approx((0.129 + 0.6) / 2)
    assert summary["answer_correctness_fixed"] == ["q28"]
