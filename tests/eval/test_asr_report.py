import json
import sys

from eval.acqpod.asr.report import asr_report, main, term_changes


def _scores(wer=0.1, pn_found=10, kw_found=20, missed=None):
    missed = missed if missed is not None else {"ep1": ["Grab"], "ep2": []}
    per = {ep: {"wer": wer, "sub": 1, "del": 1, "ins": 1, "ref_words": 100,
                "pn_found": 5, "pn_total": 6, "pn_occ": 0.9,
                "pn_occ_found": 9, "pn_occ_total": 10} for ep in missed}
    # the format score_dir writes: pn_occ is a ratio, pn_occ_found / pn_occ_total are counts
    total = {"wer": wer, "pn_found": pn_found, "pn_total": 12, "pn_occ": 0.9, "pn_occ_found": 18, "pn_occ_total": 20,
             "kw_found": kw_found, "kw_total": 25, "kw_found_in_reference": 24,
             "missed_terms": missed}
    return {"per_episode": per, "total": total, "keywords": []}


def test_term_changes_lists_gained_and_lost():
    base = _scores(missed={"ep1": ["Grab", "Qualcomm"], "ep2": ["Nvidia"]})
    cand = _scores(missed={"ep1": ["Grab", "Sequoia"], "ep2": []})
    assert term_changes(base, cand) == {
        "ep1": {"gained": ["Qualcomm"], "lost": ["Sequoia"]},
        "ep2": {"gained": ["Nvidia"], "lost": []},
    }


def test_report_states_rule_1_decision():
    base = _scores(wer=0.1000, missed={"ep1": ["Qualcomm"], "ep2": []})
    cand = _scores(wer=0.0960, missed={"ep1": [], "ep2": ["Sequoia"]})
    decision, md = asr_report("dict", base, cand)
    assert decision.adopt is True
    assert "採用標準事先固定" in md
    assert "Qualcomm" in md and "Sequoia" in md
    assert "ep1" in md and "ep2" in md

    worse_kw = _scores(wer=0.0960, kw_found=19)
    decision, md = asr_report("dict", base, worse_kw)
    assert decision.adopt is False
    assert any("答案關鍵詞少對 1 個" in r for r in decision.reasons)
    assert "答案關鍵詞少對 1 個" in md


def test_cli_writes_markdown_and_json(tmp_path, monkeypatch):
    b, c, out = tmp_path / "b.json", tmp_path / "c.json", tmp_path / "dict.md"
    b.write_text(json.dumps(_scores(wer=0.1000)), encoding="utf-8")
    c.write_text(json.dumps(_scores(wer=0.0960)), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["report", "--baseline", str(b), "--candidate", str(c),
                                      "--name", "dict", "--out", str(out)])
    main()
    assert "採用標準事先固定" in out.read_text(encoding="utf-8")
    data = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert data["adopt"] is True and data["reasons"]


def test_occurrence_row_shows_counts_and_ratio():
    _, md = asr_report("x", _scores(), _scores())
    assert "| 專有名詞 occurrence | 18/20 (90.0%) | 18/20 (90.0%) | +0 |" in md