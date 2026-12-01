"""The acqpod eval set: the 27 episodes with QA questions, their 80 questions, and reference transcripts."""
import csv
from dataclasses import dataclass
from pathlib import Path

DATA_ROOT = Path("eval/datasets/acqpod")
QA_FILE = "acquired-qa-evaluation.csv"

# the QA file_names, which are also the eval/datasets/acqpod/audio/*.mp3 stems
EPISODES = (
    "airbnb",
    "amazon_web_services",
    "amazoncom",
    "arena_show_part_ii_brooks_running_with_ceo_jim_weber",
    "berkshire_hathaway_part_i",
    "bitcoin",
    "costco",
    "disney_plus",
    "doordash",
    "enron",
    "ethereum_with_packy_mccormick",
    "ftx_with_sam_bankmanfried_mario_gabriele",
    "lvmh",
    "nintendos_origins",
    "nvidia_part_i_the_gpu_company_19932006",
    "nvidia_part_ii_the_machine_learning_company_20062022",
    "nvidia_part_iii_the_dawn_of_the_ai_era_20222023",
    "peloton",
    "porsche_with_doug_demuro",
    "qualcomm",
    "renaissance_technologies",
    "spacex",
    "the_electronic_arts_ipo_with_trip_hawkins",
    "the_nba",
    "visa",
    "walmart",
    "whatsapp",
)


@dataclass(frozen=True)
class Question:
    qid: str
    question: str
    human_answer: str
    file_name: str
    gpt4_with: str
    gpt4_with_label: str
    gpt4_without: str
    gpt4_without_label: str


def load_qa(path: Path) -> list[dict[str, str]]:
    # the QA CSV is Mac Roman (e.g. its apostrophe decodes to U+2018)
    with open(path, encoding="mac_roman", newline="") as f:
        return list(csv.DictReader(f))


def load_questions(root: Path = DATA_ROOT) -> list[Question]:
    """The QA rows in CSV order, numbered q01, q02, ..."""
    return [
        Question(
            qid=f"q{i:02d}",
            question=r["question"],
            human_answer=r["human_answer"],
            file_name=r["file_name"],
            gpt4_with=r["ai_answer_with_the_transcript"],
            gpt4_with_label=r["ai_answer_with_the_transcript_correctness"],
            gpt4_without=r["ai_answer_without_the_transcript"],
            gpt4_without_label=r["ai_answer_without_transcript_correctness"],
        )
        for i, r in enumerate(load_qa(root / QA_FILE), start=1)
    ]


def transcript_path(root: Path, name: str) -> Path:
    return root / "acquired-individual-transcripts" / "acquired-individual-transcripts" / f"{name}.txt"


def load_reference(root: Path, name: str) -> str:
    return transcript_path(root, name).read_text(encoding="utf-8")
