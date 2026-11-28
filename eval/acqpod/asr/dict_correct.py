"""ASR experiment 2: proper-noun dictionary correction.

A word is a candidate only if it has >= 4 letters and its lowercase form is neither a known word (seen
>= 3 times in the other transcripts) nor a glossary word. A candidate is replaced by the most similar
glossary term when the difflib ratio is >= the threshold. Punctuation, whitespace, possessive "'s",
all-caps style, speaker labels and the leading disclaimer are left as they are.

Anti-peeking: the glossary and the known words come only from the metadata CSV and the transcripts
outside the evaluated episodes (dataset.EPISODES).

    python -m eval.acqpod.asr.dict_correct --source DIR --out DIR
"""
import argparse
import difflib
import json
import re
from collections import Counter
from pathlib import Path

from eval.acqpod.asr.glossary import default_glossary
from eval.acqpod.asr.metrics import tokens
from eval.acqpod.dataset import DATA_ROOT, EPISODES, transcript_path

MIN_LEN = 4
# the same markers metrics.tokens strips; scoring depends on them, so they are never rewritten
PROTECTED = [
    re.compile(r"^\s*Transcript:\s*\(disclaimer:[^)]*\)"),
    re.compile(r"(?:^|(?<=\s))(?:Ben|David)(?: Gilbert| Rosenthal)?:\s"),
]
WORD = re.compile(r"(?<!\w)[A-Za-z]+(?:['’][A-Za-z]+)*(?!\w)")
POSSESSIVE = re.compile(r"^(.+?)(['’][sS])$")


def known_vocabulary(other_transcripts: list[str], min_count: int = 3) -> set[str]:
    """Lowercase word forms seen >= min_count times in the other (non-evaluated) transcripts."""
    counts = Counter(t.lower for text in other_transcripts for t in tokens(text))
    return {w for w, n in counts.items() if n >= min_count}


def _protected_spans(text: str) -> list[tuple[int, int]]:
    return [m.span() for p in PROTECTED for m in p.finditer(text)]


def _best_term(key: str, terms: list[tuple[str, str]], threshold: float) -> str | None:
    best, best_r = None, -1.0
    for lower, term in terms:
        m = difflib.SequenceMatcher(None, key, lower)
        floor = max(threshold, best_r)
        if m.real_quick_ratio() < floor or m.quick_ratio() < floor:
            continue
        r = m.ratio()
        if r >= threshold and r > best_r:  # ties keep the earlier (more frequent) glossary term
            best, best_r = term, r
    return best


def correct_text(text: str, glossary: list[str], known: set[str],
                 threshold: float = 0.85) -> tuple[str, list[dict]]:
    """Returns (corrected text, [{"from", "to", "count"}] in first-seen order)."""
    terms, seen = [], set()
    for term in glossary:
        if term.lower() not in seen:
            seen.add(term.lower())
            terms.append((term.lower(), term))
    spans = _protected_spans(text)
    cache: dict[str, str | None] = {}
    changes: dict[tuple[str, str], int] = {}

    def replace(m: re.Match) -> str:
        word = m.group(0)
        if any(s <= m.start() < e for s, e in spans):
            return word
        pm = POSSESSIVE.match(word)
        core, suffix = (pm.group(1), pm.group(2)) if pm else (word, "")
        if not core.isalpha() or len(core) < MIN_LEN:  # contractions like "couldn't" are not names
            return word
        key = core.lower()
        whole = re.sub(r"['’]", "", word).lower()
        if key in known or whole in known or key in seen:
            return word
        if key not in cache:
            cache[key] = _best_term(key, terms, threshold)
        term = cache[key]
        if term is None:
            return word
        new = term.upper() if core.isupper() and len(core) > 1 else term
        changes[(core, new)] = changes.get((core, new), 0) + 1
        return new + suffix

    out = WORD.sub(replace, text)
    return out, [{"from": f, "to": t, "count": n} for (f, t), n in changes.items()]


def _other_transcripts(root: Path) -> list[str]:
    folder = transcript_path(root, "x").parent
    others = sorted(p for p in folder.glob("*.txt") if p.stem not in EPISODES)
    return [p.read_text(encoding="utf-8") for p in others]


def correct_dir(source: Path, out: Path, root: Path = DATA_ROOT) -> dict[str, list[dict]]:
    """Corrects every evaluated episode in source into out, plus out/changes.json."""
    missing = [ep for ep in EPISODES if not (source / f"{ep}.txt").exists()]
    if missing:
        raise FileNotFoundError(f"{source} is missing episodes: {', '.join(missing)}")
    glossary = default_glossary(root)
    known = known_vocabulary(_other_transcripts(root))
    out.mkdir(parents=True, exist_ok=True)
    all_changes = {}
    for ep in EPISODES:
        with open(source / f"{ep}.txt", encoding="utf-8", newline="") as f:
            text = f.read()
        fixed, all_changes[ep] = correct_text(text, glossary, known)
        with open(out / f"{ep}.txt", "w", encoding="utf-8", newline="") as f:
            f.write(fixed)
    (out / "changes.json").write_text(json.dumps(all_changes, indent=1, ensure_ascii=False),
                                      encoding="utf-8")
    return all_changes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    changes = correct_dir(args.source, args.out)
    for ep, ch in changes.items():
        print(f"{ep}: {sum(c['count'] for c in ch)} replacements, {len(ch)} distinct")
    print(f"total: {sum(c['count'] for ch in changes.values() for c in ch)} replacements")


if __name__ == "__main__":
    main()
