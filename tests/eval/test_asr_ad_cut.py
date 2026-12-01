import json

import pytest

from eval.acqpod.asr.ad_cut import (PROMPT_V2, cut_paragraph, cut_text, find_sponsor_blocks, has_promo_marker,
                                    split_sentences)

AD = ("All right, listeners, now is a great time to thank our longtime friend of the show, ServiceNow. "
      "Go to servicenow.com slash acquired. ")
STORY = "Costco opened its first warehouse in Seattle in 1983. The membership fee was 25 dollars. "


def _llm(reply):
    calls = []

    def llm(prompt):
        calls.append(prompt)
        return reply

    llm.calls = calls
    return llm


def test_split_sentences_roundtrip():
    text = "  Hello there. Is it 1983? Yes! no end here"
    parts = split_sentences(text)
    assert "".join(parts) == text
    assert [p.strip() for p in parts] == ["Hello there.", "Is it 1983?", "Yes!", "no end here"]
    assert split_sentences("") == []


def test_split_sentences_keeps_abbreviations_together():
    text = "It's called the St. Louis bread company. Mr. Sinegal and Dr. Smith met in the U.S. Then they left."
    assert [p.strip() for p in split_sentences(text)] == [
        "It's called the St. Louis bread company.", "Mr. Sinegal and Dr. Smith met in the U.S.", "Then they left."]


@pytest.mark.parametrize("text", [
    "go to servicenow.com slash acquired", "acquired.fm slash LP", "our longtime friend of the show, Vanta",
    "join us as an acquired limited partner", "all listeners get a seven-day free trial", "use promo code ACQ",
    "this episode is sponsored by Statsig", "vanta.com/acquired"])
def test_promo_markers(text):
    assert has_promo_marker(text)


@pytest.mark.parametrize("text", [
    STORY, "So we start on the Stanford campus in the fall of 2012.",
    "It costs about $6 for DoorDash to acquire a customer.", "Then for a movie on Hulu, go watch Palm Springs.",
    "They were partners at Sequoia."])
def test_story_text_has_no_promo_marker(text):
    assert not has_promo_marker(text)


def test_paragraph_without_a_promo_marker_is_never_sent():
    llm = _llm("1, 2")
    assert cut_paragraph(STORY, llm) == (STORY, [], True)
    assert llm.calls == []


def test_listed_sentences_are_removed_and_the_rest_kept_verbatim():
    paragraph = STORY + AD
    llm = _llm("3, 4")
    kept, removed, ok = cut_paragraph(paragraph, llm)
    assert kept == STORY
    assert removed == [s.strip() for s in split_sentences(AD)]
    assert ok
    assert "1. Costco opened its first warehouse in Seattle in 1983." in llm.calls[0]
    assert "4. Go to servicenow.com slash acquired." in llm.calls[0]


def test_none_keeps_everything():
    paragraph = STORY + AD
    assert cut_paragraph(paragraph, _llm("NONE")) == (paragraph, [], True)


def test_unparsable_reply_keeps_everything_and_is_flagged():
    paragraph = STORY + AD
    assert cut_paragraph(paragraph, _llm("Sentence three looks like an ad.")) == (paragraph, [], False)


def test_out_of_range_numbers_and_think_tags_are_ignored():
    paragraph = STORY + AD
    kept, removed, ok = cut_paragraph(paragraph, _llm("<think>hmm 1</think>\n4, 9"))
    assert removed == ["Go to servicenow.com slash acquired."] and ok


def test_prompt_v2_rules_and_excerpt():
    llm = _llm("NONE")
    cut_paragraph(STORY + AD, llm)
    numbered = "\n".join(f"{i}. {s.strip()}" for i, s in enumerate(split_sentences(STORY + AD), 1))
    assert llm.calls[0] == PROMPT_V2.format(sentences=numbered)
    for rule in ("Most sentences are not advertising", "carve-outs", "never advertising"):
        assert rule in PROMPT_V2


SPONSOR = ("All right, listeners, now is a great time to talk about one of our favorite companies, Lagora. "
           "Most of you have dropped a contract into a chatbot by now. "
           "Lagora's founders approached this the way that great founders do. "
           "So if your legal team wants to check it out, go to lagora.com slash acquired and tell them that Ben "
           "and David sent you. ")


def test_sponsor_block_runs_from_the_cue_to_the_link():
    text = STORY + SPONSOR + STORY
    blocks = find_sponsor_blocks(text)
    assert [text[a:b] for a, b in blocks] == [SPONSOR]


def test_block_starts_at_the_cue_when_its_sentence_runs_on_from_the_story():
    run_on = ("they built a good sustainable business at the same time like this was going to happen yep all right "
              "listeners ")
    text = STORY + run_on + SPONSOR[len("All right, listeners, "):] + STORY
    [(a, b)] = find_sponsor_blocks(text)
    assert text[:a] == STORY + run_on and text[a:].startswith("now is a great time")


def test_cue_without_a_link_within_450_words_is_not_a_block():
    far = STORY + SPONSOR.replace("lagora.com slash acquired", "their site") + STORY * 40 + \
        "Go to vanta.com slash acquired. "
    assert find_sponsor_blocks(far) == []


def test_sponsor_blocks_are_cut_without_asking_the_model():
    text = STORY * 20 + SPONSOR + STORY * 20
    calls = []

    def llm(prompt):
        calls.append(prompt)
        return "NONE"

    out, stats, removed = cut_text(text, llm)
    assert out == STORY * 40
    assert stats["sponsor_blocks"] == 1 and stats["sentences_removed"] == 4
    assert stats["words_removed"] == len(SPONSOR.split())
    assert removed[0].startswith("All right, listeners") and calls == []


LP = "If you love Acquired, join us as an Acquired limited partner. Go to acquired.fm slash LP for a free trial. "


def test_cut_text_sends_self_promotion_to_the_model():
    text = (STORY * 40) + LP + (STORY * 40)  # several paragraphs; only one has a marker, and no sponsor cue

    def llm(prompt):
        return ", ".join(line.split(". ", 1)[0] for line in prompt.splitlines()
                         if "limited partner" in line or "acquired.fm" in line)

    out, stats, removed = cut_text(text, llm)
    assert "limited partner" not in out and out.count("Costco opened") == 80
    assert stats["sentences_removed"] == 2 and stats["words_removed"] == len(LP.split())
    assert stats["paragraphs_sent"] == 1 and stats["paragraphs"] >= 3 and stats["unparsed"] == 0
    assert stats["sponsor_blocks"] == 0
    assert json.loads(json.dumps(removed))[0].startswith("If you love Acquired")
