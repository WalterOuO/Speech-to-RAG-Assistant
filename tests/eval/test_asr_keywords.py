import json

import pytest

from eval.acqpod.asr.keywords import FROZEN_KEYWORDS, main, validate_keywords

ANSWERS = {"q01": "December 9, 2020 at $68 per share"}


def entry(keywords, qid="q01"):
    return {"qid": qid, "file_name": "airbnb", "keywords": keywords}


def test_freeze_rejects_keyword_not_in_human_answer():
    errors = validate_keywords([entry(["68", "IPO"])], ANSWERS)
    assert len(errors) == 1
    assert "q01" in errors[0] and "IPO" in errors[0]


def test_keywords_match_after_normalization():
    assert validate_keywords([entry(["december 9", "$68"])], ANSWERS) == []


def test_keyword_must_be_contiguous():
    # both words are in the answer, but not next to each other
    errors = validate_keywords([entry(["December 2020"])], ANSWERS)
    assert len(errors) == 1 and "December 2020" in errors[0]


def test_unknown_qid_and_empty_keywords_reported():
    errors = validate_keywords([entry(["68"], qid="q99"), entry([])], ANSWERS)
    assert len(errors) == 2
    assert any("q99" in e for e in errors)
    assert any("q01" in e and "empty" in e for e in errors)


def test_keyword_that_normalizes_to_nothing_is_reported():
    errors = validate_keywords([entry(["$"])], ANSWERS)
    assert len(errors) == 1


def test_frozen_path():
    assert FROZEN_KEYWORDS.as_posix() == "eval/acqpod/frozen/answer_keywords.json"


def _write_draft(path, draft):
    path.write_text(json.dumps(draft), encoding="utf-8")


def test_freeze_cli_writes_when_valid(tmp_path, monkeypatch):
    monkeypatch.setattr("eval.acqpod.asr.keywords.load_answers", lambda: ANSWERS)
    draft, out = tmp_path / "draft.json", tmp_path / "frozen" / "kw.json"
    _write_draft(draft, [entry(["$68"])])
    assert main(["freeze", "--draft", str(draft), "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8")) == [entry(["$68"])]


def test_freeze_cli_prints_all_errors_and_writes_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("eval.acqpod.asr.keywords.load_answers", lambda: ANSWERS)
    draft, out = tmp_path / "draft.json", tmp_path / "kw.json"
    _write_draft(draft, [entry(["IPO", "Nasdaq"])])
    assert main(["freeze", "--draft", str(draft), "--out", str(out)]) != 0
    printed = capsys.readouterr().out
    assert "IPO" in printed and "Nasdaq" in printed
    assert not out.exists()


def test_freeze_cli_refuses_to_overwrite(tmp_path, monkeypatch):
    monkeypatch.setattr("eval.acqpod.asr.keywords.load_answers", lambda: ANSWERS)
    draft, out = tmp_path / "draft.json", tmp_path / "kw.json"
    _write_draft(draft, [entry(["$68"])])
    out.write_text("old", encoding="utf-8")
    assert main(["freeze", "--draft", str(draft), "--out", str(out)]) != 0
    assert out.read_text(encoding="utf-8") == "old"


def test_number_keyword_validates_after_number_normalization():
    from eval.acqpod.asr.keywords import validate_keywords

    draft = [{"qid": "q48", "file_name": "x", "keywords": ["$1,200.00", "1,200"]}]
    assert validate_keywords(draft, {"q48": "It was $1,200.00 a year"}) == []


def test_keyword_validation_ignores_spaces_like_scoring():
    from eval.acqpod.asr.keywords import validate_keywords

    draft = [{"qid": "q51", "file_name": "x", "keywords": ["macOS", "Mac OS"]}]
    assert validate_keywords(draft, {"q51": "It shipped on Mac OS first"}) == []
