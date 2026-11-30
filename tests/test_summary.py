from unittest.mock import patch

from app.config import settings
from app.services.summary import MAX_SUMMARY_WORDS, SEGMENT_WORDS, summarize_episode
from app.tasks.speech_tasks import index_transcript


def test_constants():
    assert (SEGMENT_WORDS, MAX_SUMMARY_WORDS) == (2500, 50)


def test_one_call_per_segment_plus_one_merge():
    calls = []

    def llm(prompt):
        calls.append(prompt)
        return "<think>x</think>Short summary."

    out = summarize_episode(" ".join(["w"] * 6000), llm)  # 3 segments of <= 2500 words
    assert len(calls) == 4 and out == "Short summary."
    assert "50 words" in calls[-1] and "Short summary." in calls[-1]
    assert all(" ".join(["w"] * 10) in c for c in calls[:3])


def test_summary_is_cut_to_the_word_limit_and_the_prompt_uses_it():
    calls = []
    out = summarize_episode("Costco sells hot dogs.", lambda p: calls.append(p) or " ".join(["word"] * 80))
    assert len(out.split()) == MAX_SUMMARY_WORDS
    assert f"at most {MAX_SUMMARY_WORDS} words" in calls[-1]


def test_short_transcript_is_one_segment():
    calls = []
    summarize_episode("Costco sells hot dogs.", lambda p: calls.append(p) or "S.")
    assert len(calls) == 2 and "Costco sells hot dogs." in calls[0]


def test_empty_transcript_never_calls_the_summarizer(monkeypatch):
    monkeypatch.setattr(settings, "EPISODE_SUMMARY", True)
    monkeypatch.setattr(settings, "EPISODE_HEADER", True)
    with patch("app.tasks.speech_tasks.get_llm") as gl, patch("app.tasks.speech_tasks.get_vector_store"):
        assert index_transcript("   ", "a.mp3") == 0
    gl.assert_not_called()


def test_given_summary_is_used_without_calling_the_llm(monkeypatch):
    monkeypatch.setattr(settings, "EPISODE_SUMMARY", True)
    monkeypatch.setattr(settings, "EPISODE_HEADER", True)
    with patch("app.tasks.speech_tasks.get_llm") as gl, patch("app.tasks.speech_tasks.get_vector_store") as gvs:
        index_transcript("Hello there.", "a.mp3", summary="S.")
    gl.assert_not_called()
    (docs,), _ = gvs.return_value.add_documents.call_args
    assert docs[0].page_content.startswith("Episode: a\nSummary: S.\n")


def test_summary_is_generated_when_missing(monkeypatch):
    monkeypatch.setattr(settings, "EPISODE_SUMMARY", True)
    monkeypatch.setattr(settings, "EPISODE_HEADER", True)
    with patch("app.tasks.speech_tasks.get_llm") as gl, patch("app.tasks.speech_tasks.get_vector_store") as gvs:
        gl.return_value.invoke.return_value = "Made."
        index_transcript("Hello there.", "a.mp3")
    (docs,), _ = gvs.return_value.add_documents.call_args
    assert docs[0].page_content.startswith("Episode: a\nSummary: Made.\n")


def test_summary_flag_off_never_calls_the_llm(monkeypatch):
    monkeypatch.setattr(settings, "EPISODE_SUMMARY", False)
    with patch("app.tasks.speech_tasks.get_llm") as gl, patch("app.tasks.speech_tasks.get_vector_store"):
        index_transcript("Hello there.", "a.mp3")
    gl.assert_not_called()
