import pytest

from eval.acqpod.evidence.candidates import (answer_keywords, cross_episode_hits, own_episode_windows,
                                             write_draft_skeleton)


def test_answer_keywords_keeps_numbers_and_names():
    assert answer_keywords("In 1937, Hedy Lamarr") == ["1937", "Hedy", "Lamarr"]


def test_answer_keywords_dedups_in_order():
    assert answer_keywords("Visa and Visa International, 1958") == ["Visa", "International", "1958"]


def test_own_episode_windows_ranks_answer_window_first():
    t = "Intro talk here. More intro. She fled to Paris. It was 1937. Then Hollywood. Unrelated. Also unrelated."
    w = own_episode_windows("What year did she flee to Paris?", "1937", t, top_n=1)[0]
    assert "Paris" in w.text and "1937" in w.text and t[w.start:w.end] == w.text


def test_own_episode_windows_breaks_ties_by_position():
    t = "Paris one. Filler a. Filler b. Filler c. Paris two. Filler d. Filler e."
    ws = own_episode_windows("Paris?", "x", t, top_n=2)
    assert ws[0].start < ws[1].start and ws[0].score == ws[1].score == 1


def test_cross_episode_hits_needs_all_keywords_and_skips_own_episode():
    tr = {"own": "Hedy Lamarr 1937", "x": "... Hedy Lamarr left in 1937 ...", "y": "Hedy Lamarr only"}
    hits = cross_episode_hits(["Hedy", "1937"], tr, own="own")
    assert [h.file_name for h in hits] == ["x"]
    assert tr["x"][hits[0].start:hits[0].end] == hits[0].text


def test_cross_episode_hits_without_keywords_is_empty():
    assert cross_episode_hits([], {"x": "anything"}, own="own") == []


def test_draft_skeleton_is_never_overwritten(tmp_path):
    p = tmp_path / "evidence_draft.json"
    rows = [{"qid": "q01", "question": "Q", "human_answer": "A", "file_name": "ep"}]
    write_draft_skeleton(p, rows)
    first = p.read_text(encoding="utf-8")
    assert '"confirmed": false' in first and '"groups": []' in first
    with pytest.raises(FileExistsError):
        write_draft_skeleton(p, rows)
    assert p.read_text(encoding="utf-8") == first
