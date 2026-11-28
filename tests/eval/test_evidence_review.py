import pytest

from eval.acqpod.evidence.review import EvidenceError, freeze
from eval.acqpod.rag.hit import Span

TRANSCRIPTS = {
    "qualcomm": "Intro. She escaped to Paris in 1937. Later she went to Hollywood. The end.",
    "visa": "Visa started as BankAmericard in 1958. Dee Hock ran it. Dee Hock ran it.",
}


def entry(qid, groups, flags=(), confirmed=True, file_name="qualcomm"):
    return {"qid": qid, "question": "Q", "human_answer": "A", "file_name": file_name,
            "groups": [[{"file_name": f, "text": t} for f, t in g] for g in groups],
            "flags": list(flags), "note": "", "confirmed": confirmed}


def test_freeze_computes_offsets_and_groups():
    draft = [entry("q01", [[("qualcomm", "She escaped to Paris in 1937.")],
                           [("qualcomm", "went to Hollywood"), ("visa", "BankAmericard in 1958")]])]
    spans = freeze(draft, TRANSCRIPTS)
    assert spans == [
        Span("q01", "qualcomm", 0, "She escaped to Paris in 1937.", 7, 36),
        Span("q01", "qualcomm", 1, "went to Hollywood", 47, 64),
        Span("q01", "visa", 1, "BankAmericard in 1958", 16, 37),
    ]
    for s in spans:
        assert TRANSCRIPTS[s.file_name][s.start:s.end] == s.text


def test_freeze_rejects_unconfirmed_entries():
    draft = [entry("q01", [[("qualcomm", "Intro.")]], confirmed=False)]
    with pytest.raises(EvidenceError, match="q01"):
        freeze(draft, TRANSCRIPTS)


def test_freeze_rejects_text_not_found_or_repeated():
    # a span the user edited away from the transcript, and one that occurs twice: one error naming both
    draft = [entry("q01", [[("qualcomm", "She fled to Paris")]]),
             entry("q02", [[("visa", "Dee Hock ran it.")]], file_name="visa")]
    with pytest.raises(EvidenceError) as exc:
        freeze(draft, TRANSCRIPTS)
    lines = str(exc.value).splitlines()
    assert any(l.startswith("q01") and "not found" in l for l in lines)
    assert any(l.startswith("q02") and "2 times" in l for l in lines)


def test_freeze_allows_flagged_question_without_evidence():
    draft = [entry("q01", [], flags=["answer_not_in_transcript"])]
    assert freeze(draft, TRANSCRIPTS) == []


def test_freeze_rejects_unflagged_question_without_evidence_and_unknown_flags():
    draft = [entry("q01", []), entry("q02", [[]]), entry("q03", [], flags=["typo_flag"])]
    with pytest.raises(EvidenceError) as exc:
        freeze(draft, TRANSCRIPTS)
    msg = str(exc.value)
    assert "q01" in msg and "q02" in msg and "q03" in msg and "typo_flag" in msg
