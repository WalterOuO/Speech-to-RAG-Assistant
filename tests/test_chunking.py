import pytest

from app.services.chunking import build_header, episode_name, sentence_chunks, split_sentences


def test_split_sentences_roundtrip_and_abbreviations():
    text = "It's the St. Louis store. Is it 1983? Yes! no end"
    parts = split_sentences(text)
    assert "".join(parts) == text
    assert [p.strip() for p in parts] == ["It's the St. Louis store.", "Is it 1983?", "Yes!", "no end"]


def test_sentence_chunks_end_at_sentence_ends():
    text = "One two three. Four five six. Seven eight nine. Ten."
    chunks = sentence_chunks(text, max_chars=30)
    assert chunks == ["One two three. Four five six. ", "Seven eight nine. Ten."]
    assert "".join(chunks) == text


def test_overlap_repeats_whole_sentences():
    chunks = sentence_chunks("A a. B b. C c. D d.", max_chars=10, overlap_sentences=1)
    assert chunks[0] == "A a. B b. "
    assert chunks[1].startswith("B b.")


def test_run_on_text_is_cut_at_whitespace():
    text = " ".join(["word"] * 300)  # 1,499 chars, no sentence end
    chunks = sentence_chunks(text, max_chars=400)
    assert len(chunks) > 1
    assert all(len(c) <= 400 for c in chunks) and "".join(chunks) == text


def test_empty_text_has_no_chunks():
    assert sentence_chunks("", max_chars=400) == []


@pytest.mark.parametrize("filename, name", [
    ("nvidia_part_i_the_gpu_company_19932006.mp3", "nvidia part i the gpu company 19932006"),
    ("My Show (ep 3).mp3", "My Show (ep 3)"), ("clip", "clip"), ("a-b_c.m4a", "a b c")])
def test_episode_name_from_odd_filenames(filename, name):
    assert episode_name(filename) == name


def test_header_lines():
    assert build_header("costco.mp3", None) == "Episode: costco\n"
    assert build_header("costco.mp3", "Warehouse club history.") == \
        "Episode: costco\nSummary: Warehouse club history.\n"
