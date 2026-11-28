import json

import pytest

from eval.acqpod.exclusions import freeze, load_excluded


def test_freeze_keeps_only_confirmed_exclusions():
    p = [{"qid": "q11", "flags": ["ambiguous_wording"], "reason": "r1", "exclude": True, "question": "", "human_answer": ""},
         {"qid": "q12", "flags": ["answer_not_unique"], "reason": "r2", "exclude": False, "question": "", "human_answer": ""}]
    assert freeze(p) == [{"qid": "q11", "flags": ["ambiguous_wording"], "reason": "r1"}]


def test_freeze_rejects_undecided_and_names_them():
    p = [{"qid": "q11", "flags": [], "reason": "", "exclude": None},
         {"qid": "q15", "flags": [], "reason": "", "exclude": "yes"}]
    with pytest.raises(ValueError, match="q11.*q15"):
        freeze(p)


def test_load_excluded_returns_qids(tmp_path):
    path = tmp_path / "excluded.json"
    path.write_text(json.dumps([{"qid": "q11", "flags": [], "reason": ""},
                                {"qid": "q54", "flags": [], "reason": ""}]), encoding="utf-8")
    assert load_excluded(path) == frozenset({"q11", "q54"})
