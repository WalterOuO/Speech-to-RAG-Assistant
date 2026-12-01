"""ASR experiment 3: qwen3:8b spelling correction of transcripts, paragraph by paragraph.

.\\eval\\docker_eval.ps1 eval.acqpod.asr.llm_correct --source DIR --out DIR [--episodes a,b]

Reads <source>/<episode>.txt, writes <out>/<episode>.txt and merges <out>/stats.json
({"episodes": {ep: {"paragraphs", "reverted"}}, "total": {...}}). Episodes that already have a .txt in
<out> are skipped, so an interrupted run resumes where it stopped. A paragraph whose word count changes
by more than MAX_WORD_CHANGE (empty reply, rewrite, dropped sentences) keeps its original text.
The terms are the same glossary terms as the ASR prompt (anti-peeking: metadata plus the transcripts
outside the evaluated episodes) plus the episode's metadata title.
Needs Ollama with the GPU free of the ASR model.
"""
import argparse
import json
import re
from pathlib import Path
from typing import Callable

from eval.acqpod.dataset import DATA_ROOT, EPISODES

PARAGRAPH_WORDS = 300
MAX_WORD_CHANGE = 0.05
MAX_TERMS = 60  # same cut as glossary.build_prompt

PROMPT_V1 = (
    "Fix speech-recognition spelling errors in this podcast transcript excerpt, especially names of people, "
    "companies and products. Change only misspelled words. Do not rephrase, summarize, add or remove "
    "sentences, or change speaker labels. Return only the corrected excerpt.\n"
    "Known names: {terms}\n"
    "Excerpt:\n"
    "{paragraph}"
)

_THINK = re.compile(r"<think>.*?</think>", re.S)
_SENTENCE_END = re.compile(r"[.?!][\"')\]]*$")


def split_paragraphs(text: str, size: int = PARAGRAPH_WORDS) -> list[str]:
    """Cut after the first sentence end (.?!) once a paragraph has `size` words, or at 1.5 * size words
    when no sentence ends. A tail under size / 4 words joins the previous paragraph. "".join() == text."""
    words = list(re.finditer(r"\S+", text))
    cuts, count = [0], 0
    for i, w in enumerate(words[:-1]):
        count += 1
        if (count >= size and _SENTENCE_END.search(w.group())) or count >= int(size * 1.5):
            cuts.append(words[i + 1].start())
            count = 0
    if len(cuts) > 1 and count + 1 < size / 4:  # count + 1: the last word is not counted in the loop
        cuts.pop()
    cuts.append(len(text))
    return [text[a:b] for a, b in zip(cuts, cuts[1:])] or [text]


def correct_paragraph(paragraph: str, terms: list[str], llm: Callable[[str], str]) -> tuple[str, bool]:
    """(text, reverted). The paragraph's leading/trailing whitespace is kept around the corrected text."""
    body = paragraph.strip()
    if not body:
        return paragraph, False
    reply = _THINK.sub("", llm(PROMPT_V1.format(terms=", ".join(terms), paragraph=body))).strip()
    n_old, n_new = len(body.split()), len(reply.split())
    if abs(n_new - n_old) > MAX_WORD_CHANGE * n_old:
        return paragraph, True
    lead = paragraph[: len(paragraph) - len(paragraph.lstrip())]
    trail = paragraph[len(paragraph.rstrip()):]
    return lead + reply + trail, False


def correct_text(text: str, terms: list[str], llm: Callable[[str], str]) -> tuple[str, dict]:
    out, reverted = [], 0
    paragraphs = split_paragraphs(text)
    for p in paragraphs:
        fixed, back = correct_paragraph(p, terms, llm)
        out.append(fixed)
        reverted += back
    return "".join(out), {"paragraphs": len(paragraphs), "reverted": reverted}


def merge_stats(path: Path, ep: str, row: dict) -> dict:
    """Add one episode to stats.json, keeping earlier (interrupted) runs, and recompute the total."""
    stats = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"episodes": {}}
    stats["episodes"][ep] = row
    stats["total"] = {k: sum(r[k] for r in stats["episodes"].values()) for k in ("paragraphs", "reverted")}
    path.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    return stats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--episodes", default=",".join(EPISODES))
    args = ap.parse_args()

    from app.db.vector_store import get_llm
    from eval.acqpod.asr.glossary import _title, default_glossary, load_metadata

    args.out.mkdir(parents=True, exist_ok=True)
    todo = [ep for ep in args.episodes.split(",") if not (args.out / f"{ep}.txt").exists()]
    print(f"{len(todo)} episodes to correct -> {args.out}", flush=True)
    if not todo:
        return

    glossary = default_glossary(DATA_ROOT)[:MAX_TERMS]
    meta = {r["file_name"]: r for r in load_metadata(DATA_ROOT)}
    model = get_llm(temperature=0.0, seed=42)
    llm = lambda prompt: model.invoke(prompt)  # noqa: E731

    for ep in todo:
        text = (args.source / f"{ep}.txt").read_text(encoding="utf-8")
        terms = glossary + [_title(meta.get(ep, {"blog_title": ep}))]  # smoke clips: no metadata
        fixed, row = correct_text(text, terms, llm)
        merge_stats(args.out / "stats.json", ep, row)  # before the .txt, so every .txt has its stats
        (args.out / f"{ep}.txt").write_text(fixed, encoding="utf-8")
        print(ep, json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
