"""Evidence candidates for labelling: where in the reference transcripts each question is answered.

For each question: the best 3-sentence windows of its own episode, and passages of the other evaluated
episodes that mention every answer keyword (a question can be answerable from more than one episode).

python -m eval.acqpod.evidence.candidates
Writes eval/results/01-setup/evidence/candidates.jsonl (one row per question) and the
evidence_draft.json skeleton, which it never overwrites (it holds the hand-made labels).
"""
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from eval.acqpod.asr.metrics import tokens
from eval.acqpod.dataset import DATA_ROOT, EPISODES, load_questions, load_reference

OUT = Path("eval/results/01-setup/evidence")

STOPWORDS = frozenset(
    "the a an and of in on for with to from at by is was were what who which how when did do does "
    "that this it its as be".split())


@dataclass(frozen=True)
class Window:
    start: int
    end: int
    score: int
    text: str


def _content_words(text: str) -> set[str]:
    return {t.lower for t in tokens(text) if t.lower not in STOPWORDS}


def answer_keywords(answer: str) -> list[str]:
    """Tokens of the answer that contain a digit or start uppercase (original case), minus stopwords,
    deduplicated in order."""
    out: list[str] = []
    for t in tokens(answer):
        if (t.cased[0].isupper() or any(c.isdigit() for c in t.cased)) and t.lower not in STOPWORDS \
                and t.cased not in out:
            out.append(t.cased)
    return out


def _sentences(text: str) -> list[tuple[int, int]]:
    spans, pos = [], 0
    for m in re.finditer(r"(?<=[.?!])\s+", text):
        spans.append((pos, m.start()))
        pos = m.end()
    if pos < len(text):
        spans.append((pos, len(text)))
    return spans


def own_episode_windows(question: str, answer: str, transcript: str, top_n: int = 5,
                        window_sentences: int = 3) -> list[Window]:
    """Windows of `window_sentences` consecutive sentences (sliding by one), scored by how many distinct
    question/answer content words they contain; best first, earlier window first on ties."""
    wanted = _content_words(question) | _content_words(answer)
    sents = _sentences(transcript)
    windows = []
    for i in range(max(1, len(sents) - window_sentences + 1)):
        group = sents[i:i + window_sentences]
        if not group:
            break
        start, end = group[0][0], group[-1][1]
        text = transcript[start:end]
        windows.append(Window(start, end, len(wanted & _content_words(text)), text))
    return sorted(windows, key=lambda w: (-w.score, w.start))[:top_n]


@dataclass(frozen=True)
class Hit:
    file_name: str
    start: int
    end: int
    text: str


def cross_episode_hits(keywords: list[str], transcripts: dict[str, str], own: str, radius: int = 300,
                       limit: int = 10) -> list[Hit]:
    """Passages of episodes other than `own`: +-radius characters around each occurrence of the first
    keyword (case-insensitive) that also contain every other keyword. Occurrences inside the previous
    hit are skipped so one passage is reported once."""
    if not keywords:
        return []
    first = re.compile(re.escape(keywords[0]), re.IGNORECASE)
    hits: list[Hit] = []
    for name, text in transcripts.items():
        if name == own:
            continue
        last_end = -1
        for m in first.finditer(text):
            if m.start() < last_end:
                continue
            start, end = max(0, m.start() - radius), min(len(text), m.end() + radius)
            window = text[start:end]
            if all(k.lower() in window.lower() for k in keywords):
                hits.append(Hit(name, start, end, window))
                last_end = end
                if len(hits) >= limit:
                    return hits
    return hits


def write_draft_skeleton(path: Path, rows: list[dict]) -> None:
    """One unconfirmed, unlabelled entry per question. Refuses to overwrite an existing draft."""
    if path.exists():
        raise FileExistsError(f"{path} already exists; it holds the evidence labels, not overwriting")
    draft = [{"qid": r["qid"], "question": r["question"], "human_answer": r["human_answer"],
              "file_name": r["file_name"], "groups": [], "flags": [], "note": "", "confirmed": False}
             for r in rows]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    questions = load_questions()
    transcripts = {ep: load_reference(DATA_ROOT, ep) for ep in EPISODES}
    rows = []
    for q in questions:
        rows.append({
            "qid": q.qid, "question": q.question, "human_answer": q.human_answer, "file_name": q.file_name,
            "own_windows": [asdict(w) for w in own_episode_windows(q.question, q.human_answer,
                                                                   transcripts[q.file_name])],
            "cross_hits": [asdict(h) for h in cross_episode_hits(answer_keywords(q.human_answer),
                                                                 transcripts, own=q.file_name)],
        })
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "candidates.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)} questions -> {OUT / 'candidates.jsonl'}")
    try:
        write_draft_skeleton(OUT / "evidence_draft.json", rows)
        print(f"draft skeleton -> {OUT / 'evidence_draft.json'}")
    except FileExistsError as e:
        print(e)


if __name__ == "__main__":
    main()
