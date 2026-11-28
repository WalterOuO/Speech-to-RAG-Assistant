"""ASR scoring: normalization, WER with frozen exclusion regions, proper-noun and keyword recall.

Normalization is the one used for step 0 (lowercase, strip punctuation, fillers, speaker labels and
the leading disclaimer). It is deliberately not Whisper's EnglishTextNormalizer.
"""
import difflib
import re
from collections import Counter
from dataclasses import dataclass
from typing import NamedTuple

import jiwer

FILLERS = {"um", "uh", "mm", "hmm", "mhm"}

# Reference word positions, half-open [start, end). start == end marks extra hypothesis text there.
Region = tuple[int, int]


class Token(NamedTuple):
    lower: str
    cased: str
    sentence_start: bool


def tokens(text: str) -> list[Token]:
    text = re.sub(r"^\s*Transcript:\s*\(disclaimer:[^)]*\)", " ", text)
    # speaker labels can sit mid-line; "|" marks a sentence boundary
    text = re.sub(r"(?:^|(?<=\s))(?:Ben|David)(?: Gilbert| Rosenthal)?:\s", " | ", text)
    text = text.replace("%", " percent").replace("&", " and ")
    text = re.sub(r"[‘’']", "", text)  # we've -> weve, on both sides alike
    text = re.sub(r"[-–—/]", " ", text)
    out, start = [], True
    for raw in text.split():
        if raw == "|":
            start = True
            continue
        w = re.sub(r"[^\w]", "", raw)
        if w and w.lower() not in FILLERS:
            out.append(Token(w.lower(), w, start))
            start = False
        if re.search(r"[.?!]$", raw):
            start = True
    return out


@dataclass
class WerResult:
    wer: float
    substitutions: int
    deletions: int
    insertions: int
    ref_words: int


def _opcodes(ref: list[Token], hyp: list[Token]):
    a, b = [t.lower for t in ref], [t.lower for t in hyp]
    return difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()


def find_unmatched_regions(ref: list[Token], hyp: list[Token], min_len: int = 30) -> list[Region]:
    return [(i1, i2) for op, i1, i2, j1, j2 in _opcodes(ref, hyp)
            if op != "equal" and max(i2 - i1, j2 - j1) >= min_len]


def _in_region(i1: int, i2: int, regions: list[Region]) -> bool:
    return any((i1 < e and i2 > s) or (i1 == i2 and s <= i1 <= e) for s, e in regions)


def wer_excluding(ref: list[Token], hyp: list[Token], regions: list[Region]) -> WerResult:
    keep_r = [t.lower for i, t in enumerate(ref) if not _in_region(i, i + 1, regions)]
    keep_h = []
    for _op, i1, i2, j1, j2 in _opcodes(ref, hyp):
        if not _in_region(i1, i2, regions):
            keep_h += [t.lower for t in hyp[j1:j2]]
    o = jiwer.process_words(" ".join(keep_r), " ".join(keep_h))
    return WerResult(o.wer, o.substitutions, o.deletions, o.insertions, len(keep_r))


I_WORDS = {"i", "im", "ive", "ill", "id"}


def proper_noun_terms(ref: list[Token], regions: list[Region]) -> Counter[str]:
    """Rough proper nouns: capitalized, not sentence-initial, not I-words, outside the regions."""
    return Counter(t.lower for i, t in enumerate(ref)
                   if t.cased[0].isupper() and not t.sentence_start and t.lower not in I_WORDS
                   and not _in_region(i, i + 1, regions))


@dataclass
class RecallResult:
    found: set[str]
    missed: set[str]
    unique: float
    occurrences: float


def term_recall(terms: Counter[str], hyp: list[Token]) -> RecallResult:
    hc = Counter(t.lower for t in hyp)
    found = {w for w in terms if hc[w] > 0}
    occ = sum(min(hc[w], n) for w, n in terms.items())
    total = sum(terms.values())
    return RecallResult(found, set(terms) - found,
                        len(found) / len(terms) if terms else 0.0, occ / total if total else 0.0)


SCALES = {"thousand": 10**3, "million": 10**6, "billion": 10**9, "trillion": 10**12}
NUMBER_WORDS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                "sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety "
                "hundred thousand million billion trillion").split()
_NUM = "(?:" + "|".join(NUMBER_WORDS) + ")"
# a run of number words ("a hundred and thirty million", "twenty-five", "two point five"); alpha2digit is
# applied to these runs only, since on free text it also turns words like "OS" into "0" and "first" into "1st"
NUMBER_RUN = re.compile(rf"\b{_NUM}(?:(?:[\s-]+(?:and[\s-]+|point[\s-]+)?){_NUM})*\b", re.I)


def _scale(m: re.Match) -> str:
    value = float(m.group(1)) * SCALES[m.group(2).lower()]
    return str(int(value)) if value.is_integer() else m.group(0)


def normalize_numbers(text: str) -> str:
    """One way of writing numbers, for answer-keyword matching only (WER keeps `tokens` as it is):
    spelled-out numbers become digits (twelve hundred -> 1200, two -> 2), thousands separators and
    zero decimals go (1,200.00 -> 1200), and a digit with a scale word is multiplied out
    (130 million -> 130000000)."""
    from text_to_num import alpha2digit

    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)
    text = re.sub(r"(\d)\.0+(?!\d)", r"\1", text)
    # before alpha2digit, which would turn a lone "million" into "1000000" (130 million -> "130 1000000")
    text = re.sub(r"(\d+(?:\.\d+)?)\s+(thousand|million|billion|trillion)\b", _scale, text, flags=re.I)
    return NUMBER_RUN.sub(lambda m: alpha2digit(m.group(0), "en", threshold=0), text)


def keyword_tokens(text: str) -> list[Token]:
    """`tokens` after `normalize_numbers`: the normalization answer keywords and texts are matched in."""
    return tokens(normalize_numbers(text))


def phrase_in(text: list[str], phrase: list[str]) -> bool:
    """Whether `phrase` occurs in `text` (both lowercase words) as consecutive words, ignoring the spaces
    between them: "mac os" matches "macos" and the other way round, as the same word written two ways."""
    target = "".join(phrase)
    if not target:
        return False
    for i in range(len(text)):
        joined = ""
        for word in text[i:]:
            joined += word
            if not target.startswith(joined):
                break
            if joined == target:
                return True
    return False


def keyword_recall(keywords: list[str], text_tokens: list[Token]) -> list[bool]:
    """Whether each keyword occurs as consecutive words, spaces ignored (`phrase_in`).
    `text_tokens` must come from `keyword_tokens`."""
    text = [t.lower for t in text_tokens]
    return [phrase_in(text, [t.lower for t in keyword_tokens(kw)]) for kw in keywords]
