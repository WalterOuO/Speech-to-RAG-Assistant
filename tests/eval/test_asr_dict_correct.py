import json

from eval.acqpod.asr import dict_correct, glossary
from eval.acqpod.asr.dict_correct import correct_dir, correct_text, known_vocabulary
from eval.acqpod.dataset import transcript_path


def test_close_misspelling_replaced_by_glossary_term():
    out, changes = correct_text("They sold the modem business to Qualcom in 1999.", ["Qualcomm"], set())
    assert out == "They sold the modem business to Qualcomm in 1999."
    assert changes == [{"from": "Qualcom", "to": "Qualcomm", "count": 1}]


def test_known_words_are_never_replaced():
    known = known_vocabulary(["a great idea, great team, great results"])
    assert "great" in known
    # "greate" would match "great" at 0.91 if "great" were not known
    out, changes = correct_text("That was a great quarter.", ["Grab", "Greate"], known)
    assert out == "That was a great quarter."
    assert changes == []


def test_known_vocabulary_counts_lowercase_forms_at_min_count():
    known = known_vocabulary(["Apple apple APPLE banana banana"], min_count=3)
    assert "apple" in known
    assert "banana" not in known


def test_below_threshold_left_alone():
    # "Qualm" vs "qualcomm": ratio 2*4/13 = 0.62
    out, changes = correct_text("No qualms about it.", ["Qualcomm"], set())
    assert out == "No qualms about it."
    assert changes == []


def test_short_words_and_glossary_words_untouched():
    # "Nvd" is shorter than 4; "nvidia" is itself a glossary word, so "Nvidias" must not pull it
    out, changes = correct_text("Nvd NVIDIA Nvidia", ["Nvda", "NVIDIA", "Nvidias"], set())
    assert out == "Nvd NVIDIA Nvidia"
    assert changes == []


def test_speaker_labels_and_punctuation_preserved():
    out, changes = correct_text("Ben: Qualcom's chips, Qualcom.", ["Qualcomm"], set())
    assert out == "Ben: Qualcomm's chips, Qualcomm."
    assert changes == [{"from": "Qualcom", "to": "Qualcomm", "count": 2}]


def test_speaker_label_and_disclaimer_never_rewritten():
    text = ("Transcript: (disclaimer: may contain unintentionally confusing, inaccurate and/or amusing "
            "transcription errors)\n\nDavida: hi.\nDavid Rosenthal: Qualcom.")
    # "Davida" is not a speaker label, so it may change; the real label "David Rosenthal:" may not
    out, _ = correct_text(text, ["Qualcomm", "Davidx", "Rosenthall", "Transcripts", "disclaimers"], set())
    assert out.startswith("Transcript: (disclaimer: may contain unintentionally confusing, inaccurate "
                          "and/or amusing transcription errors)")
    assert "\nDavid Rosenthal: Qualcomm." in out


def test_all_caps_stays_all_caps():
    out, _ = correct_text("QUALCOM rules", ["Qualcomm"], set())
    assert out == "QUALCOMM rules"


def test_correct_dir_uses_only_other_episodes(tmp_path, monkeypatch):
    monkeypatch.setattr(dict_correct, "EPISODES", ("ep1",))
    monkeypatch.setattr(glossary, "EPISODES", ("ep1",))
    root = tmp_path / "data"
    (root).mkdir()
    (root / "acquired_metadata.csv").write_text("post_title,blog_title\nQualcomm,Qualcomm\n", encoding="utf-8")
    ref = transcript_path(root, "x").parent
    ref.mkdir(parents=True)
    # the evaluated episode's reference would make "qualcom" known if it were read
    (ref / "ep1.txt").write_text("qualcom qualcom qualcom", encoding="utf-8")
    (ref / "other.txt").write_text("we talked about chips", encoding="utf-8")
    src, out = tmp_path / "src", tmp_path / "out"
    src.mkdir()
    (src / "ep1.txt").write_text("Ben: Qualcom chips.", encoding="utf-8")

    correct_dir(src, out, root)

    assert (out / "ep1.txt").read_text(encoding="utf-8") == "Ben: Qualcomm chips."
    changes = json.loads((out / "changes.json").read_text(encoding="utf-8"))
    assert changes == {"ep1": [{"from": "Qualcom", "to": "Qualcomm", "count": 1}]}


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
