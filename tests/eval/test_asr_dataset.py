from pathlib import Path

from eval.acqpod.asr.dataset import asr_questions, load_qa, transcript_path


def test_asr_questions_keeps_only_the_four_episodes(tmp_path):
    p = tmp_path / "qa.csv"
    p.write_bytes("question,human_answer,file_name\nQ1,A1,qualcomm\nQ2,A2,costco\nQ3,Fr\x8fres,enron\n".encode("latin-1"))
    qs = asr_questions(load_qa(p))
    assert [q["file_name"] for q in qs] == ["qualcomm", "enron"]
    assert qs[1]["human_answer"] == "Frères"


def test_transcript_path_points_into_the_nested_folder():
    assert transcript_path(Path("root"), "qualcomm") == Path(
        "root/acquired-individual-transcripts/acquired-individual-transcripts/qualcomm.txt")
