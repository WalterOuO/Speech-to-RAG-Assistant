import json

from eval.acqpod.asr.transcribe import merge_timing, pending_episodes


def test_pending_episodes_skips_finished(tmp_path):
    (tmp_path / "a.txt").write_text("done", encoding="utf-8")
    assert pending_episodes(tmp_path, ["a", "b"], force=False) == ["b"]
    assert pending_episodes(tmp_path, ["a", "b"], force=True) == ["a", "b"]


def test_merge_timing_keeps_earlier_episodes_on_resume(tmp_path):
    p = tmp_path / "timing.json"
    p.write_text(json.dumps({"a": {"asr_s": 1.0}, "b": {"asr_s": 2.0}}), encoding="utf-8")
    merge_timing(p, {"b": {"asr_s": 3.0}, "c": {"asr_s": 4.0}})
    assert json.loads(p.read_text(encoding="utf-8")) == {
        "a": {"asr_s": 1.0}, "b": {"asr_s": 3.0}, "c": {"asr_s": 4.0}}


def test_merge_timing_creates_the_file(tmp_path):
    p = tmp_path / "timing.json"
    merge_timing(p, {"a": {"asr_s": 1.0}})
    assert json.loads(p.read_text(encoding="utf-8")) == {"a": {"asr_s": 1.0}}
