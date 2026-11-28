import pytest

from collections import Counter

from eval.acqpod.asr.metrics import (
    find_unmatched_regions,
    keyword_recall,
    proper_noun_terms,
    term_recall,
    tokens,
    wer_excluding,
)


def toks(s):
    return tokens(s)


def test_tokens_drop_fillers_punctuation_and_disclaimer():
    text = "Transcript: (disclaimer: may contain errors) Ben: Um, we met Qualcomm. David: Uh yes."
    assert [t.lower for t in tokens(text)] == ["we", "met", "qualcomm", "yes"]


def test_speaker_label_mid_line_is_removed_and_starts_sentence():
    toks = tokens("that was it David: Irwin Jacobs founded it")
    assert [t.lower for t in toks] == ["that", "was", "it", "irwin", "jacobs", "founded", "it"]
    assert toks[3].sentence_start is True and toks[4].sentence_start is False


def test_tokens_strip_curly_apostrophes():
    assert [t.lower for t in tokens("Hedy‘s and Hedy’s and Hedy's")] == ["hedys", "and", "hedys", "and", "hedys"]


def test_find_unmatched_regions_marks_long_replacement_only():
    ref = toks("a b c " + " ".join(f"ad{i}" for i in range(30)) + " d e")
    hyp = toks("a b c " + " ".join(f"other{i}" for i in range(31)) + " d e")
    assert find_unmatched_regions(ref, hyp, min_len=30) == [(3, 33)]


def test_short_mismatch_is_not_a_region():
    assert find_unmatched_regions(toks("a b c d"), toks("a x c d"), min_len=30) == []


def test_wer_excluding_ignores_region_and_counts_the_rest():
    # the error sits at index 0, away from the region, so difflib keeps it as its own opcode
    ref = toks("a b c " + " ".join(f"ad{i}" for i in range(30)) + " d e")
    hyp = toks("z b c " + " ".join(f"other{i}" for i in range(31)) + " d e")
    r = wer_excluding(ref, hyp, [(3, 33)])
    assert (r.substitutions, r.deletions, r.insertions, r.ref_words) == (1, 0, 0, 5)
    assert r.wer == pytest.approx(0.2)


def test_frozen_region_applies_to_a_different_hypothesis():
    ref = toks("a b c " + " ".join(f"ad{i}" for i in range(30)) + " d e")
    hyp2 = toks("a b c " + " ".join(f"zz{i}" for i in range(28)) + " d e")
    assert wer_excluding(ref, hyp2, [(3, 33)]).wer == 0.0


def test_proper_noun_terms_skip_sentence_start_i_words_and_regions():
    ref = toks("The deal. Then Qualcomm and Irwin met. I said Qualcomm.")
    assert proper_noun_terms(ref, []) == Counter({"qualcomm": 2, "irwin": 1})
    assert proper_noun_terms(ref, [(3, 4)]) == Counter({"qualcomm": 1, "irwin": 1})


def test_term_recall_unique_and_occurrences():
    r = term_recall(Counter({"qualcomm": 2, "irwin": 1}), toks("qualcomm erwin"))
    assert r.found == {"qualcomm"} and r.missed == {"irwin"}
    assert r.unique == pytest.approx(0.5) and r.occurrences == pytest.approx(1 / 3)


def test_keyword_recall_matches_phrases_after_normalization():
    assert keyword_recall(["$68 per share", "Hedy‘s"], toks("it was 68 per share for Hedy's patent")) == [True, True]
    assert keyword_recall(["Irwin Jacobs"], toks("erwin jacobs")) == [False]


def test_normalize_numbers_unifies_number_formats():
    from eval.acqpod.asr.metrics import normalize_numbers

    assert normalize_numbers("$1,200.00 per year") == "$1200 per year"
    assert normalize_numbers("twelve hundred dollars") == "1200 dollars"
    assert normalize_numbers("130 million") == normalize_numbers("one hundred thirty million") == "130000000"
    assert normalize_numbers("two months") == "2 months"
    assert normalize_numbers("a 2.5 percent fee") == "a 2.5 percent fee"


def test_keyword_recall_matches_across_number_formats():
    from eval.acqpod.asr.metrics import keyword_recall, keyword_tokens

    text = keyword_tokens("It cost twelve hundred dollars, and three years later 130 million members joined.")
    assert keyword_recall(["$1,200.00", "3 years", "one hundred thirty million members", "4 hours"], text) == [
        True, True, True, False]


def test_wer_tokens_keep_number_words():
    # WER normalization is fixed by the spec and must not change
    from eval.acqpod.asr.metrics import tokens

    assert [t.lower for t in tokens("three years, $1,200.00")] == ["three", "years", "120000"]


def test_keyword_recall_ignores_spaces_between_words():
    # the same word written with or without a space (Mac OS / macOS) must match both ways
    from eval.acqpod.asr.metrics import keyword_recall, keyword_tokens

    assert keyword_recall(["Mac OS", "Home Depot"], keyword_tokens("It ran on macOS, sold at HomeDepot.")) == [
        True, True]
    assert keyword_recall(["macOS"], keyword_tokens("the classic Mac OS team")) == [True]
    # words that only appear apart from each other still do not match
    assert keyword_recall(["Home Depot"], keyword_tokens("home improvement and a depot")) == [False]


def test_normalize_numbers_leaves_non_number_words_alone():
    # alpha2digit alone turns "OS" into "0" and "first" into "1st"; only number words may change
    from eval.acqpod.asr.metrics import normalize_numbers

    assert normalize_numbers("Mac OS first shipped") == "Mac OS first shipped"
    assert normalize_numbers("a hundred and thirty million members") == "a 130000000 members"
    assert normalize_numbers("twenty-five years and two months") == "25 years and 2 months"
