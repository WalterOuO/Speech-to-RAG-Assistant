"""ASR scoring over any transcript folder, and drafting the exclusion regions (step 3, Task 1)."""
from pathlib import Path

import pytest

from eval.acqpod.asr import freeze_regions, score
from eval.acqpod.dataset import transcript_path

EPS = ("ep_a", "ep_b")

REF = {
    "ep_a": "Ben: We talked to Jensen at Nvidia about the cloud. David: Then we went to Santa Clara.",
    "ep_b": "Ben: Costco sells hot dogs. David: And Walmart sells everything to everyone.",
}
HYP = {
    "ep_a": "Ben: We talked to Jensen at Nvidia about a cloud. David: Then we went to Santa Clara.",
    "ep_b": "Ben: Costco sells hot dogs. David: And sells everything to everyone today.",
}


def _write_ref(root: Path, ep: str, text: str) -> None:
    p = transcript_path(root, ep)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.fixture
def two_episodes(tmp_path, monkeypatch):
    monkeypatch.setattr(score, "EPISODES", EPS)
    monkeypatch.setattr(freeze_regions, "EPISODES", EPS)
    root, hyp_dir = tmp_path / "data", tmp_path / "variant"
    hyp_dir.mkdir()
    for ep in EPS:
        _write_ref(root, ep, REF[ep])
        (hyp_dir / f"{ep}.txt").write_text(HYP[ep], encoding="utf-8")
    return root, hyp_dir


def test_score_dir_totals_over_episodes(two_episodes):
    root, hyp_dir = two_episodes
    regions = {ep: [] for ep in EPS}
    keywords = [{"qid": "q01", "file_name": "ep_b", "keywords": ["Walmart", "hot dogs"]}]
    s = score.score_dir(hyp_dir, regions, keywords, root=root)

    per, t = s["per_episode"], s["total"]
    assert set(per) == set(EPS)
    errors = sum(p["sub"] + p["del"] + p["ins"] for p in per.values())
    assert errors == 3  # ep_a: the->a; ep_b: Walmart deleted, "today" inserted
    assert t["wer"] == pytest.approx(errors / sum(p["ref_words"] for p in per.values()))
    assert t["pn_found"] == sum(p["pn_found"] for p in per.values())
    assert t["pn_total"] == sum(p["pn_total"] for p in per.values())
    assert t["pn_found"] == t["pn_total"] - 1  # only Walmart is missed
    assert t["missed_terms"] == {"ep_a": [], "ep_b": ["walmart"]}
    assert t["pn_occ"] == pytest.approx(t["pn_occ_found"] / t["pn_occ_total"])
    assert t["pn_occ_found"] == t["pn_occ_total"] - 1
    assert (t["kw_found"], t["kw_total"], t["kw_found_in_reference"]) == (1, 2, 2)
    assert s["keywords"][0]["qid"] == "q01"
    assert s["keywords"][0]["in_asr"] == [False, True]


def test_score_dir_rejects_missing_episode(two_episodes):
    root, hyp_dir = two_episodes
    (hyp_dir / "ep_b.txt").unlink()
    with pytest.raises(FileNotFoundError, match="ep_b"):
        score.score_dir(hyp_dir, {ep: [] for ep in EPS}, [], root=root)


def _words(prefix: str, n: int) -> str:
    return " ".join(f"{prefix}{i}" for i in range(n))


@pytest.mark.parametrize("inserted, expected", [(35, [[20, 55]]), (29, [])])
def test_draft_regions_finds_30_word_gap(tmp_path, monkeypatch, inserted, expected):
    monkeypatch.setattr(freeze_regions, "EPISODES", ("ep_a",))
    root, baseline = tmp_path / "data", tmp_path / "baseline"
    baseline.mkdir()
    head, tail = _words("head", 20), _words("tail", 20)
    _write_ref(root, "ep_a", f"{head} {_words('ad', inserted)} {tail}")
    (baseline / "ep_a.txt").write_text(f"{head} {tail}", encoding="utf-8")

    regions, review = freeze_regions.draft_regions(baseline, root=root)

    assert regions == {"ep_a": expected}
    assert "ep_a" in review


def test_freeze_decisions_keeps_only_confirmed_regions_for_every_episode():
    import pytest

    from eval.acqpod.asr.freeze_regions import freeze_decisions

    decisions = [{"episode": "ep_a", "ref": [10, 250], "exclude": True},
                 {"episode": "ep_a", "ref": [900, 900], "exclude": True},
                 {"episode": "ep_b", "ref": [5, 300], "exclude": False}]
    assert freeze_decisions(decisions, ["ep_a", "ep_b", "ep_c"]) == {
        "ep_a": [[10, 250], [900, 900]], "ep_b": [], "ep_c": []}
    with pytest.raises(ValueError, match="ep_b"):
        freeze_decisions([{"episode": "ep_b", "ref": [1, 2], "exclude": None}], ["ep_b"])
