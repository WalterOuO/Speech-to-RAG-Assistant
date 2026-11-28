import importlib
import sys

import pytest
from unittest.mock import patch
from app.config import settings
from app.tasks import speech_tasks


def test_whisper_model_name_comes_from_settings(monkeypatch):
    fake_whisper = sys.modules["whisper"]  # conftest swaps in a fake package
    monkeypatch.setattr(settings, "WHISPER_MODEL", "tiny")
    fake_whisper.load_model.reset_mock()
    try:
        importlib.reload(speech_tasks)
        fake_whisper.load_model.assert_called_once_with("tiny")
    finally:
        monkeypatch.undo()
        importlib.reload(speech_tasks)


def test_split_transcript_numbers_chunks_and_sets_source():
    docs = speech_tasks.split_transcript("word " * 600, "ep.mp3")  # 3000 chars -> >= 3 chunks
    assert len(docs) >= 3
    assert [d.metadata for d in docs] == [{"source_audio": "ep.mp3", "chunk_id": i} for i in range(len(docs))]


def test_index_transcript_writes_to_the_named_collection():
    with patch("app.tasks.speech_tasks.get_vector_store") as gvs:
        n = speech_tasks.index_transcript("some text", "ep.mp3", "acqpod_baseline")
    gvs.assert_called_once_with("acqpod_baseline")
    assert n == 1
    gvs.return_value.add_documents.assert_called_once()


@pytest.mark.parametrize("text", ["", "   \n"])
def test_index_transcript_skips_empty_transcript(text):
    with patch("app.tasks.speech_tasks.get_vector_store") as gvs:
        assert speech_tasks.index_transcript(text, "ep.mp3") == 0
    gvs.assert_not_called()


def _run_task(task_id, *args):
    speech_tasks.process_audio_task.push_request(id=task_id)
    try:
        return speech_tasks.process_audio_task(*args)
    finally:
        speech_tasks.process_audio_task.pop_request()


def test_process_audio_task_success(tmp_path):
    out = tmp_path / "test.txt"
    with patch("app.tasks.speech_tasks.transcribe", return_value="This is a test transcript.") as tr, \
         patch("app.tasks.speech_tasks.index_transcript", return_value=1) as idx, \
         patch("app.tasks.speech_tasks.update_status") as status:
        res = _run_task("task_123", "test.wav", "test.wav", str(out))

    assert res == {"filename": "test.wav", "status": "completed"}
    tr.assert_called_once_with("test.wav")
    assert out.read_text(encoding="utf-8") == "This is a test transcript."
    idx.assert_called_once_with("This is a test transcript.", "test.wav")
    status.assert_called_once_with("test.wav", "task_123", "completed")


def test_process_audio_task_handles_silent_audio(tmp_path):
    out = tmp_path / "silence.txt"
    with patch("app.tasks.speech_tasks.transcribe", return_value=""), \
         patch("app.tasks.speech_tasks.get_vector_store") as gvs, \
         patch("app.tasks.speech_tasks.update_status") as status:
        res = _run_task("task_silent", "silence.wav", "silence.wav", str(out))

    assert res == {"filename": "silence.wav", "status": "completed"}
    status.assert_called_once_with("silence.wav", "task_silent", "completed")
    gvs.return_value.add_documents.assert_not_called()
    assert out.read_text(encoding="utf-8") == ""


def test_process_audio_task_failure(tmp_path):
    with patch("app.tasks.speech_tasks.transcribe", side_effect=RuntimeError("CUDA OOM")), \
         patch("app.tasks.speech_tasks.update_status") as status:
        with pytest.raises(RuntimeError, match="CUDA OOM"):
            _run_task("task_err_999", "test.wav", "test.wav", str(tmp_path / "t.txt"))

    status.assert_called_once_with("test.wav", "task_err_999", "failed: CUDA OOM")
