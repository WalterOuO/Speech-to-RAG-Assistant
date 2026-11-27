"""The acqpod ASR subset: the 4 episodes with downloaded audio and their 20 QA questions."""
import csv
from pathlib import Path

ASR_EPISODES = ("qualcomm", "spacex", "enron", "bitcoin")


def load_qa(path: Path) -> list[dict[str, str]]:
    # the QA CSV is Mac Roman (e.g. its apostrophe decodes to U+2018)
    with open(path, encoding="mac_roman", newline="") as f:
        return list(csv.DictReader(f))


def asr_questions(qa: list[dict]) -> list[dict]:
    return [q for q in qa if q["file_name"] in ASR_EPISODES]


def transcript_path(root: Path, name: str) -> Path:
    return root / "acquired-individual-transcripts" / "acquired-individual-transcripts" / f"{name}.txt"
