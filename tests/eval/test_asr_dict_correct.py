import json

from eval.acqpod.asr import dict_correct, glossary
from eval.acqpod.asr.dict_correct import correct_dir, correct_text, known_word
from eval.acqpod.dataset import transcript_path

NEVER = lambda w: False  # noqa: E731  no word is known: isolates the other rules


def test_close_misspelling_replaced_by_glossary_term():
    out, changes = correct_text("They sold the modem business to Qualcom in 1999.", ["Qualcomm"], NEVER)
    assert out == "They sold the modem business to Qualcomm in 1999."
    assert changes == [{"from": "Qualcom", "to": "Qualcomm", "count": 1}]


def test_known_words_are_never_replaced():
    # "Greate" would match "Great" at 0.91 if "great" were not known
    out, changes = correct_text("That was a Great quarter.", ["Grab", "Greate"], lambda w: w == "great")
    assert out == "That was a Great quarter."
    assert changes == []


def test_known_word_uses_general_english_frequency():
    # real but rare names and terms the 173 other episodes barely mention are known in general English
    for w in ("Kmart", "Audi", "Ericsson", "Arkansas", "shaders", "handsets"):
        assert known_word(w), w
    # ASR misspellings are not
    for w in ("Qualcom", "Nvidea", "Peleton"):
        assert not known_word(w), w


def test_real_rare_names_survive_with_known_word():
    out, changes = correct_text("Kmart, Audi and Ericsson.", ["Kart", "Saudi", "Erickson"], known_word)
    assert out == "Kmart, Audi and Ericsson."
    assert changes == []


def test_lowercase_words_are_never_replaced():
    # only words the ASR wrote as names (capitalized) are candidates
    out, changes = correct_text("we sent packets and shaders", ["Packers", "Sanders"], NEVER)
    assert out == "we sent packets and shaders"
    assert changes == []


def test_replacement_must_share_the_first_letter():
    # "Xualcomm" vs "qualcomm": ratio 0.875, but a different first letter
    out, changes = correct_text("Xualcomm chips", ["Qualcomm"], NEVER)
    assert out == "Xualcomm chips"
    assert changes == []


def test_terms_that_only_chop_letters_off_are_not_used():
    # plural/singular and truncations: Raptors -> Raptor, Americard -> America, Strauss -> Straus
    out, changes = correct_text("Raptors, Americard, Strauss", ["Raptor", "America", "Straus"], NEVER)
    assert out == "Raptors, Americard, Strauss"
    assert changes == []


def test_acronyms_are_never_replaced():
    # more than one capital letter: FDMA, CTIA, CSPs, GPTs are acronyms, not misspelled names
    out, changes = correct_text("FDMA and CTIA, CSPs and GPTs", ["FDA", "CIA", "CSS", "GPs"], NEVER)
    assert out == "FDMA and CTIA, CSPs and GPTs"
    assert changes == []


def test_below_threshold_left_alone():
    # "Qualms" vs "qualcomm": ratio 2*4/14 = 0.57
    out, changes = correct_text("No Qualms about it.", ["Qualcomm"], NEVER)
    assert out == "No Qualms about it."
    assert changes == []


def test_short_words_and_glossary_words_untouched():
    # "Nvd" is shorter than 4; "nvidia" is itself a glossary word, so "Nvidias" must not pull it
    out, changes = correct_text("Nvd NVIDIA Nvidia", ["Nvda", "NVIDIA", "Nvidias"], NEVER)
    assert out == "Nvd NVIDIA Nvidia"
    assert changes == []


def test_speaker_labels_and_punctuation_preserved():
    out, changes = correct_text("Ben: Qualcom's chips, Qualcom.", ["Qualcomm"], NEVER)
    assert out == "Ben: Qualcomm's chips, Qualcomm."
    assert changes == [{"from": "Qualcom", "to": "Qualcomm", "count": 2}]


def test_speaker_label_and_disclaimer_never_rewritten():
    text = ("Transcript: (disclaimer: may contain unintentionally confusing, inaccurate and/or amusing "
            "transcription errors)\n\nDavida: hi.\nDavid Rosenthal: Qualcom.")
    # "Davida" is not a speaker label, so it may change; the real label "David Rosenthal:" may not
    out, _ = correct_text(text, ["Qualcomm", "Davidx", "Rosenthall", "Transcripts", "Disclaimers"], NEVER)
    assert out.startswith("Transcript: (disclaimer: may contain unintentionally confusing, inaccurate "
                          "and/or amusing transcription errors)")
    assert "\nDavid Rosenthal: Qualcomm." in out


def test_all_caps_words_are_left_alone():
    # all caps counts as an acronym under the one-capital rule
    out, changes = correct_text("QUALCOM rules", ["Qualcomm"], NEVER)
    assert out == "QUALCOM rules"
    assert changes == []


def test_correct_dir_glossary_never_reads_evaluated_episodes(tmp_path, monkeypatch):
    monkeypatch.setattr(dict_correct, "EPISODES", ("ep1",))
    monkeypatch.setattr(glossary, "EPISODES", ("ep1",))
    root = tmp_path / "data"
    root.mkdir()
    (root / "acquired_metadata.csv").write_text("post_title,blog_title\nChips,Chips\n", encoding="utf-8")
    ref = transcript_path(root, "x").parent
    ref.mkdir(parents=True)
    # the evaluated episode's reference would put "Qualcomm" in the glossary if it were read
    (ref / "ep1.txt").write_text("we said Qualcomm, then Qualcomm, then Qualcomm again", encoding="utf-8")
    (ref / "other.txt").write_text("we talked about chips", encoding="utf-8")
    src, out = tmp_path / "src", tmp_path / "out"
    src.mkdir()
    (src / "ep1.txt").write_text("Ben: Qualcom chips.", encoding="utf-8")

    correct_dir(src, out, root)

    assert (out / "ep1.txt").read_text(encoding="utf-8") == "Ben: Qualcom chips."
    assert json.loads((out / "changes.json").read_text(encoding="utf-8")) == {"ep1": []}


def test_correct_dir_rejects_missing_episode(tmp_path, monkeypatch):
    monkeypatch.setattr(dict_correct, "EPISODES", ("ep1", "ep2"))
    src = tmp_path / "src"
    src.mkdir()
    (src / "ep1.txt").write_text("x", encoding="utf-8")
    try:
        correct_dir(src, tmp_path / "out", tmp_path)
    except FileNotFoundError as e:
        assert "ep2" in str(e)
    else:
        raise AssertionError("expected FileNotFoundError")
