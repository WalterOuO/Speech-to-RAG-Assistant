"""Proper-noun glossary for ASR prompting and correction.

Anti-peeking: the glossary may only come from the metadata CSV or from transcripts of episodes outside
the evaluated episodes, never from the 27 evaluated episodes' reference transcripts or their human answers.
"""
import csv
from collections import Counter
from pathlib import Path

from eval.acqpod.dataset import EPISODES, transcript_path
from eval.acqpod.asr.metrics import I_WORDS, tokens

# capitalized in titles ("The Complete History of ...") but not names
FUNCTION_WORDS = {"the", "a", "an", "and", "of", "in", "on", "for", "with", "to", "from", "at", "by"}
# the scraper stored this site heading as blog_title for some episodes
PLACEHOLDER_TITLE = "Related Episodes"


def _title(meta_row: dict) -> str:
    title = meta_row.get("blog_title", "")
    return meta_row.get("post_title", "") if title == PLACEHOLDER_TITLE else title


def _is_term(lower: str, cased: str) -> bool:
    return cased[0].isupper() and lower not in I_WORDS and lower not in FUNCTION_WORDS


def build_glossary(metadata_rows: list[dict], other_transcripts: list[str], min_count: int = 3,
                   source_names: list[str] | None = None) -> list[str]:
    """Capitalized title words plus capitalized non-sentence-initial words seen >= min_count times in
    the other transcripts. Ordered by transcript frequency (most common first), ties alphabetical, so a
    prompt that keeps only the first N terms keeps the most common names."""
    bad = [n for n in source_names or [] if n in EPISODES]
    if bad:
        raise ValueError(f"glossary must not read evaluated episodes' transcripts: {bad}")

    counts: Counter[str] = Counter()
    lowercase: Counter[str] = Counter()
    forms: dict[str, Counter[str]] = {}
    for text in other_transcripts:
        for t in tokens(text):
            if t.sentence_start:
                continue
            if _is_term(t.lower, t.cased):
                counts[t.lower] += 1
                forms.setdefault(t.lower, Counter())[t.cased] += 1
            elif t.cased.islower():
                lowercase[t.lower] += 1
    # words like "Yeah" or "New" are capitalized mid-sentence now and then but are mostly lowercase
    terms = {w for w, n in counts.items() if n >= min_count and n > lowercase[w]}

    for row in metadata_rows:
        for field in (row.get("post_title", ""), _title(row)):
            for t in tokens(field):
                if _is_term(t.lower, t.cased):
                    terms.add(t.lower)
                    forms.setdefault(t.lower, Counter())[t.cased] += 1

    ranked = sorted(terms, key=lambda w: (-counts[w], w))
    return [forms[w].most_common(1)[0][0] for w in ranked]


def build_prompt(meta_row: dict, glossary: list[str], max_terms: int = 60) -> str:
    return f"{_title(meta_row)}. " + ", ".join(glossary[:max_terms])


def load_metadata(root: Path) -> list[dict]:
    with open(root / "acquired_metadata.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def default_glossary(root: Path) -> list[str]:
    """The experiment glossary: all metadata rows plus every transcript outside the evaluated episodes."""
    folder = transcript_path(root, "x").parent
    others = sorted(p for p in folder.glob("*.txt") if p.stem not in EPISODES)
    return build_glossary(load_metadata(root), [p.read_text(encoding="utf-8") for p in others],
                          source_names=[p.stem for p in others])
