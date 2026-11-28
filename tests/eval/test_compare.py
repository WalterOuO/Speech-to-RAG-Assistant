import json

import pytest

from eval.acqpod.compare import Decision, decide, main


@pytest.mark.parametrize("recall, precision, correctness, expected", [
    ("better", "same", None, Decision("needs_answers", "1")),
    ("better", "same", "same", Decision("adopt", "1")),
    ("same", "better", "same", Decision("adopt", "2")),
    ("same", "better", "worse", Decision("keep", "3")),
    ("worse", "better", None, Decision("keep", "4")),
    ("same", "same", None, Decision("keep", "4")),
])
def test_decide_rules(recall, precision, correctness, expected):
    assert decide(recall, precision, correctness) == expected


def _run(path, scores):
    path.mkdir()
    (path / "ragas.jsonl").write_text(
        "".join(json.dumps({"qid": f"q{i + 1:02d}", **s}) + "\n" for i, s in enumerate(scores)), encoding="utf-8")


def test_compare_cli_writes_report(tmp_path):
    old = [{"context_precision": 0.5, "context_recall": 0.4} for _ in range(10)]
    new = [{"context_precision": 0.5, "context_recall": 0.8} for _ in range(9)] + [{"context_precision": 0.5}]
    _run(tmp_path / "old", old)
    _run(tmp_path / "new", new)
    assert main([str(tmp_path / "old"), str(tmp_path / "new"), "--out", str(tmp_path / "cmp")]) == 0
    report = json.loads((tmp_path / "cmp" / "comparison.json").read_text(encoding="utf-8"))
    assert report["decision"]["action"] == "needs_answers"
    recall = report["metrics"]["context_recall"]
    assert recall["verdict"] == "better" and recall["dropped"] == ["q10"] and len(recall["ci"]) == 2
    assert "context_precision" in report["metrics"]
    assert (tmp_path / "cmp" / "comparison.md").exists()
