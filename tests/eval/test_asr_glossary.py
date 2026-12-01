import pytest

from eval.acqpod.asr.glossary import build_glossary, build_prompt


def test_build_glossary_never_reads_the_four_eval_episodes():
    meta = [{"post_title": "Qualcomm", "blog_title": "The Qualcomm Story", "file_name": "qualcomm"}]
    others = ["we talked about Irwin and Irwin and Irwin today"]
    g = build_glossary(meta, others, min_count=3)
    assert "Irwin" in g and "Qualcomm" in g


def test_build_glossary_rejects_eval_episode_transcripts():
    with pytest.raises(ValueError):
        build_glossary([], ["x"], min_count=3, source_names=["qualcomm"])


def test_build_glossary_drops_rare_and_function_words_and_ranks_by_frequency():
    meta = [{"post_title": "Costco", "blog_title": "The History of Costco", "file_name": "costco"}]
    others = ["so Apple and Apple and Apple met Nvidia and Nvidia and Nvidia and Nvidia, then Sony once"]
    g = build_glossary(meta, others, min_count=3)
    assert g[:2] == ["Nvidia", "Apple"]
    assert "Sony" not in g and "The" not in g and "Costco" in g and "History" in g


def test_build_glossary_drops_words_usually_written_lowercase():
    others = ["oh Yeah, Yeah, Yeah, yeah yeah yeah yeah and Intel, Intel, Intel"]
    assert build_glossary([], others, min_count=3) == ["Intel"]


def test_build_prompt_starts_with_title_and_caps_terms():
    p = build_prompt({"blog_title": "The Qualcomm Story"}, [f"T{i}" for i in range(100)], max_terms=3)
    assert p == "The Qualcomm Story. T0, T1, T2"


def test_build_prompt_falls_back_to_post_title_for_scraped_placeholder():
    p = build_prompt({"blog_title": "Related Episodes", "post_title": "SpaceX"}, ["Musk"], max_terms=3)
    assert p == "SpaceX. Musk"
