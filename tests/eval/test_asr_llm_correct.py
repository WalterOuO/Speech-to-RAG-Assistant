"""ASR experiment 3: qwen3:8b correction with a 5% word-change guard (fake llm, no Ollama)."""
from eval.acqpod.asr.llm_correct import (
    MAX_WORD_CHANGE,
    PARAGRAPH_WORDS,
    correct_paragraph,
    correct_text,
    split_paragraphs,
)


def _sentences(n_words: int, per_sentence: int = 10) -> str:
    words = [f"w{i}" for i in range(n_words)]
    out = []
    for i in range(0, n_words, per_sentence):
        out.append(" ".join(words[i:i + per_sentence]) + ".")
    return "Ben: " + " ".join(out) + "\n"


def test_constants():
    assert PARAGRAPH_WORDS == 300
    assert MAX_WORD_CHANGE == 0.05


def test_split_paragraphs_roundtrip_and_size():
    text = _sentences(900)
    parts = split_paragraphs(text)
    assert "".join(parts) == text
    assert len(parts) == 3
    for p in parts:
        assert 250 <= len(p.split()) <= 350
        assert p.rstrip().endswith(".")  # cut at a sentence end


def test_split_paragraphs_without_sentence_ends_still_bounded():
    text = " ".join(f"w{i}" for i in range(1000))
    parts = split_paragraphs(text)
    assert "".join(parts) == text
    assert all(len(p.split()) <= 1.5 * PARAGRAPH_WORDS for p in parts)


def test_split_paragraphs_short_and_empty():
    assert split_paragraphs("Ben: hi there.") == ["Ben: hi there."]
    assert "".join(split_paragraphs("")) == ""


def test_paragraph_reverted_when_word_count_changes_over_5_percent():
    para = " ".join(f"w{i}" for i in range(100))

    out, reverted = correct_paragraph(para, ["Qualcomm"], lambda p: " ".join(["x"] * 94))
    assert reverted is True
    assert out == para

    reply = " ".join(["x"] * 96)
    out, reverted = correct_paragraph(para, ["Qualcomm"], lambda p: reply)
    assert reverted is False
    assert out == reply

    out, reverted = correct_paragraph(para, ["Qualcomm"], lambda p: "")
    assert reverted is True
    assert out == para


def test_think_tags_stripped():
    out, reverted = correct_paragraph("fixd text", [], lambda p: "<think>x</think> fixed text")
    assert (out, reverted) == ("fixed text", False)

    multiline = "<think>\nlet me\nthink\n</think>\n\nfixed text\n"
    assert correct_paragraph("fixd text", [], lambda p: multiline) == ("fixed text", False)


def test_surrounding_whitespace_of_paragraph_kept():
    out, reverted = correct_paragraph("\nfixd text. ", [], lambda p: "fixed text.")
    assert (out, reverted) == ("\nfixed text. ", False)


def test_prompt_contains_terms_and_excerpt():
    seen = []

    def llm(prompt: str) -> str:
        seen.append(prompt)
        return "Ben: Qualcomm makes chips."

    correct_paragraph("Ben: Qualcom makes chips.", ["Qualcomm", "Irwin Jacobs"], llm)
    assert seen == [
        "Fix speech-recognition spelling errors in this podcast transcript excerpt, especially names of "
        "people, companies and products. Change only misspelled words. Do not rephrase, summarize, add or "
        "remove sentences, or change speaker labels. Return only the corrected excerpt.\n"
        "Known names: Qualcomm, Irwin Jacobs\n"
        "Excerpt:\n"
        "Ben: Qualcom makes chips."
    ]


def test_correct_text_joins_paragraphs_and_counts_reverts():
    text = _sentences(900)
    calls = []

    def llm(prompt: str) -> str:
        calls.append(prompt)
        excerpt = prompt.split("Excerpt:\n", 1)[1]
        return "" if len(calls) == 2 else excerpt.replace("w1 ", "W1 ")

    out, stats = correct_text(text, ["X"], llm)
    assert stats == {"paragraphs": 3, "reverted": 1}
    assert len(calls) == 3
    assert out == text.replace("w1 ", "W1 ", 1)
