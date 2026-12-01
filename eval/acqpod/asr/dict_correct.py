"""ASR experiment 2: proper-noun dictionary correction.

A word is a candidate only if the ASR wrote it capitalized (as a name) with exactly one capital letter
(acronyms such as FDMA or CSPs are left alone), it has >= 4 letters, it is not a
glossary word, and it is not a known word: a word with a general-English Zipf frequency >= KNOWN_ZIPF in
wordfreq (once per 100 million words), so real but rare names such as Kmart or Audi are kept while
misspellings such as Qualcom are not. A candidate is replaced by the most similar glossary term that
starts with the same letter, is not a mere prefix of the word (Raptors -> Raptor, Americard -> America,
Strauss -> Straus are refused; Qualcom -> Qualcomm is allowed),
and has a difflib ratio >= the threshold. Punctuation, whitespace, possessive "'s", all-caps style,
speaker labels and the leading disclaimer are left as they are.

Anti-peeking: the glossary comes only from the metadata CSV and the transcripts outside the evaluated
episodes (dataset.EPISODES); known words come from wordfreq's general-English data.

    python -m eval.acqpod.asr.dict_correct --source DIR --out DIR
"""
import argparse
import difflib
import json
import re
from pathlib import Path
from typing import Callable

from eval.acqpod.asr.glossary import default_glossary
from eval.acqpod.dataset import DATA_ROOT, EPISODES

MIN_LEN = 4
# the same markers metrics.tokens strips; scoring depends on them, so they are never rewritten
PROTECTED = [
    re.compile(r"^\s*Transcript:\s*\(disclaimer:[^)]*\)"),
    re.compile(r"(?:^|(?<=\s))(?:Ben|David)(?: Gilbert| Rosenthal)?:\s"),
]
WORD = re.compile(r"(?<!\w)[A-Za-z]+(?:['’][A-Za-z]+)*(?!\w)")
POSSESSIVE = re.compile(r"^(.+?)(['’][sS])$")


KNOWN_ZIPF = 2.0


def known_word(word: str) -> bool:
    """A real English word or common name: general-English Zipf frequency >= KNOWN_ZIPF (wordfreq)."""
    from wordfreq import zipf_frequency

    return zipf_frequency(word.lower(), "en") >= KNOWN_ZIPF


def _protected_spans(text: str) -> list[tuple[int, int]]:
    return [m.span() for p in PROTECTED for m in p.finditer(text)]


def _best_term(key: str, terms: list[tuple[str, str]], threshold: float) -> str | None:
    best, best_r = None, -1.0
    for lower, term in terms:
        if lower[0] != key[0] or key.startswith(lower):
            continue  # a different first letter, or the term would only chop letters off (Raptors -> Raptor)
        m = difflib.SequenceMatcher(None, key, lower)
        floor = max(threshold, best_r)
        if m.real_quick_ratio() < floor or m.quick_ratio() < floor:
            continue
        r = m.ratio()
        if r >= threshold and r > best_r:  # ties keep the earlier (more frequent) glossary term
            best, best_r = term, r
    return best


def correct_text(text: str, glossary: list[str], known: Callable[[str], bool],
                 threshold: float = 0.85) -> tuple[str, list[dict]]:
    """Returns (corrected text, [{"from", "to", "count"}] in first-seen order)."""
    terms, seen = [], set()
    for term in glossary:
        if term.lower() not in seen:
            seen.add(term.lower())
            terms.append((term.lower(), term))
    spans = _protected_spans(text)
    cache: dict[str, str | None] = {}
    known_cache: dict[str, bool] = {}
    changes: dict[tuple[str, str], int] = {}

    def replace(m: re.Match) -> str:
        word = m.group(0)
        if any(s <= m.start() < e for s, e in spans):
            return word
        pm = POSSESSIVE.match(word)
        core, suffix = (pm.group(1), pm.group(2)) if pm else (word, "")
        if not core.isalpha() or len(core) < MIN_LEN:  # contractions like "couldn't" are not names
            return word
        if not core[0].isupper():  # only words the ASR wrote as names
            return word
        if sum(ch.isupper() for ch in core) > 1:  # acronyms (FDMA, CTIA, CSPs) are not misspelled names
            return word
        key = core.lower()
        if key in seen:
            return word
        if key not in known_cache:
            known_cache[key] = known(key)
        if known_cache[key]:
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



def correct_dir(source: Path, out: Path, root: Path = DATA_ROOT) -> dict[str, list[dict]]:
    """Corrects every evaluated episode in source into out, plus out/changes.json."""
    missing = [ep for ep in EPISODES if not (source / f"{ep}.txt").exists()]
    if missing:
        raise FileNotFoundError(f"{source} is missing episodes: {', '.join(missing)}")
    glossary = default_glossary(root)
    out.mkdir(parents=True, exist_ok=True)
    all_changes = {}
    for ep in EPISODES:
        with open(source / f"{ep}.txt", encoding="utf-8", newline="") as f:
            text = f.read()
        fixed, all_changes[ep] = correct_text(text, glossary, known_word)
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
