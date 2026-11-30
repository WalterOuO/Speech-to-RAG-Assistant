import importlib
import sys
from types import SimpleNamespace

import pytest
from unittest.mock import MagicMock, patch
from app.tasks import speech_tasks


def seg(text):
    return SimpleNamespace(text=text)


def test_importing_speech_tasks_loads_no_model():
    fw = sys.modules["faster_whisper"]  # conftest swaps in a fake package
    fw.WhisperModel.reset_mock()
    importlib.reload(speech_tasks)
    fw.WhisperModel.assert_not_called()


def test_get_asr_pipeline_builds_turbo_on_gpu():
    fw = sys.modules["faster_whisper"]
    fw.WhisperModel.reset_mock()
    fw.BatchedInferencePipeline.reset_mock()
    speech_tasks.get_asr_pipeline.cache_clear()
    try:
        p = speech_tasks.get_asr_pipeline()
        assert speech_tasks.get_asr_pipeline() is p
        fw.WhisperModel.assert_called_once_with("large-v3-turbo", device="cuda", compute_type="float16")
        fw.BatchedInferencePipeline.assert_called_once_with(model=fw.WhisperModel.return_value)
        assert p is fw.BatchedInferencePipeline.return_value
    finally:
        speech_tasks.get_asr_pipeline.cache_clear()


def test_transcribe_joins_segments_with_turbo_settings():
    pipe = MagicMock()
    pipe.transcribe.return_value = (iter([seg(" Hello "), seg("world. ")]), MagicMock())
    with patch("app.tasks.speech_tasks.get_asr_pipeline", return_value=pipe):
        assert speech_tasks.transcribe("a.mp3") == "Hello world."
    pipe.transcribe.assert_called_once_with("a.mp3", batch_size=16, language="en")


def test_transcribe_passes_prompt_and_hotwords_only_when_given():
    pipe = MagicMock()
    pipe.transcribe.side_effect = lambda *a, **kw: (iter([seg("x")]), MagicMock())
    with patch("app.tasks.speech_tasks.get_asr_pipeline", return_value=pipe):
        speech_tasks.transcribe("a.mp3", initial_prompt="P")
        speech_tasks.transcribe("a.mp3", hotwords="H")
    first, second = (c.kwargs for c in pipe.transcribe.call_args_list)
    assert first["initial_prompt"] == "P" and "hotwords" not in first
    assert second["hotwords"] == "H" and "initial_prompt" not in second


def test_split_transcript_numbers_chunks_and_sets_source(monkeypatch):
    # the pre-step-4 path: character chunks, no header (product defaults are V4 since Task 8)
    from app.config import settings
    monkeypatch.setattr(settings, "CHUNK_STRATEGY", "chars")
    monkeypatch.setattr(settings, "CHUNK_SIZE", 1000)
    monkeypatch.setattr(settings, "EPISODE_HEADER", False)
    docs = speech_tasks.split_transcript("word " * 600, "ep.mp3")  # 3000 chars -> >= 3 chunks
    assert len(docs) >= 3
    assert [d.metadata for d in docs] == [{"source_audio": "ep.mp3", "chunk_id": i} for i in range(len(docs))]


def test_split_transcript_sentences_with_header(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "CHUNK_STRATEGY", "sentences")
    monkeypatch.setattr(settings, "CHUNK_SIZE", 30)
    monkeypatch.setattr(settings, "EPISODE_HEADER", True)
    docs = speech_tasks.split_transcript("One two three. Four five six. Seven eight nine.", "costco.mp3")
    assert [d.page_content for d in docs] == ["Episode: costco\nOne two three. Four five six. ",
                                              "Episode: costco\nSeven eight nine."]
    assert docs[0].metadata == {"source_audio": "costco.mp3", "chunk_id": 0, "header": "Episode: costco\n",
                                "body": "One two three. Four five six. "}


def test_split_transcript_summary_needs_its_flag(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "EPISODE_HEADER", True)
    monkeypatch.setattr(settings, "EPISODE_SUMMARY", False)
    docs = speech_tasks.split_transcript("Hello.", "a.mp3", summary="S.")
    assert docs[0].metadata["header"] == "Episode: a\n"
    monkeypatch.setattr(settings, "EPISODE_SUMMARY", True)
    docs = speech_tasks.split_transcript("Hello.", "a.mp3", summary="S.")
    assert docs[0].page_content == "Episode: a\nSummary: S.\nHello."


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
