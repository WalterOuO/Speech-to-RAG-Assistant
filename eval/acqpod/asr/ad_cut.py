"""ASR experiment 4: remove ad reads and show self-promotion from transcripts, sentence by sentence.

.\\eval\\docker_eval.ps1 eval.acqpod.asr.ad_cut --source DIR --out DIR [--episodes a,b]

Sponsor reads are cut by rule: from the sentence with a SPONSOR_START cue to the sentence with the sponsor's
link (SPONSOR_END), at most MAX_SPONSOR_WORDS words apart. The rest is cut into the same ~300-word
paragraphs as experiment 3; only paragraphs with a promo marker (PROMO_MARKERS) go to qwen3:8b, as numbered
sentences, and the model lists the advertising ones (mostly the show's self-promotion). Those sentences are dropped; every other
sentence is kept verbatim (the model never rewrites text). An unparsable reply keeps the whole paragraph.
The model sees only the transcript excerpt: no reference transcript, no frozen exclusion regions (those
were found by diffing against the reference, so using them here would be peeking) and no human_answer.

Writes <out>/<episode>.txt, merges <out>/stats.json ({"episodes": {ep: {...}}, "total": {...}}) and
<out>/removed/<episode>.json (the dropped sentences, for review). Episodes that already have a .txt in
<out> are skipped, so an interrupted run resumes. Needs Ollama with the GPU free of the ASR model.
"""
import argparse
import json
import re
from pathlib import Path
from typing import Callable

from eval.acqpod.asr.llm_correct import split_paragraphs
from eval.acqpod.dataset import EPISODES

# v1 (prompt only, every paragraph sent) cut story text on the doordash smoke run: ~25 of 81 removed
# sentences were content, ~17 were carve-outs. v2 sends only paragraphs with a promo marker and states the
# rules below.
PROMPT_V2 = (
    "Below is an excerpt from a business podcast transcript, split into numbered sentences.\n"
    "List the numbers of the sentences that are advertising: a sponsor read (thanking or promoting a sponsor "
    "or partner of the show, its products, offers or links) or the show promoting itself (its membership or "
    "LP program, email list, Slack or community, merchandise, or asking listeners to subscribe or share).\n"
    "Most sentences are not advertising. Sentences about the company, people or events of the episode's "
    "story are never advertising, even next to an ad. The hosts' carve-outs (personal recommendations of "
    "shows, films, books or products) are not advertising either.\n"
    "Reply with only the numbers separated by commas, or NONE.\n\n"
    "{sentences}"
)

# wording that only shows up in ad reads and show promotion; a paragraph without any is never sent
PROMO_MARKERS = re.compile(
    r"slash acquired|\.com/acquired|acquired\.fm|friends? of the show|limited partner|\bLP\b|free trial|"
    r"promo code|sponsor|brought to you by", re.I)
# v2 kept most of each sponsor read: a read is ~415 words and spans paragraphs that have no marker. Reads
# follow one script, from a cue to the sponsor's link (105 cues in the 27 ASR transcripts, most reads
# 414-416 words), so v3 cuts them by rule and leaves only the show's self-promotion to the model.
SPONSOR_START = re.compile(
    r"now is (?:a|the) (?:great|good|perfect) time to (?:talk about|tell you about|thank|tell everyone about)", re.I)
SPONSOR_END = re.compile(r"(?:\.com|dot com) slash acquired|\.com/acquired", re.I)
MAX_SPONSOR_WORDS = 450
MAX_LEAD_WORDS = 8  # a cue's sentence may start with "All right, listeners,"; a longer lead is story text
_THINK = re.compile(r"<think>.*?</think>", re.S)
_CUT = re.compile(r"[.?!][\"')\]]*\s+")
_ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "st", "jr", "sr", "vs", "mt", "ft"}
STAT_KEYS = ("paragraphs", "paragraphs_sent", "sentences", "sponsor_blocks", "sentences_removed",
             "words_removed", "unparsed")


def has_promo_marker(text: str) -> bool:
    return PROMO_MARKERS.search(text) is not None


def _is_abbreviation(text: str, period: int) -> bool:
    word = re.search(r"([A-Za-z]+)$", text[:period])
    return text[period] == "." and word is not None and word.group(1).lower() in _ABBREVIATIONS


def split_sentences(text: str) -> list[str]:
    """Cut after each sentence end (.?! plus closing quotes) and the whitespace that follows it, except after
    a title abbreviation such as "St." or "Mr.". "".join() == text."""
    if not text:
        return []
    cuts = [0] + [m.end() for m in _CUT.finditer(text)
                  if m.end() < len(text) and not _is_abbreviation(text, m.start())] + [len(text)]
    return [text[a:b] for a, b in zip(cuts, cuts[1:])]


def find_sponsor_blocks(text: str) -> list[tuple[int, int]]:
    """Character spans of sponsor reads: from the start of the sentence with a SPONSOR_START cue to the end
    of the sentence with the next SPONSOR_END link, when the link comes within MAX_SPONSOR_WORDS words."""
    bounds, pos = [], 0
    for s in split_sentences(text):
        bounds.append((pos, pos + len(s)))
        pos += len(s)

    def sentence_at(i: int) -> tuple[int, int]:
        return next(b for b in bounds if b[0] <= i < b[1])

    blocks = []
    for cue in SPONSOR_START.finditer(text):
        if blocks and cue.start() < blocks[-1][1]:
            continue
        link = SPONSOR_END.search(text, cue.end())
        if link is None or len(text[cue.start():link.start()].split()) > MAX_SPONSOR_WORDS:
            continue
        start = sentence_at(cue.start())[0]
        if len(text[start:cue.start()].split()) > MAX_LEAD_WORDS:  # unpunctuated run-on from the story
            start = cue.start()
        blocks.append((start, sentence_at(link.start())[1]))
    return blocks


def _parse(reply: str, n: int) -> set[int] | None:
    reply = _THINK.sub("", reply).strip()
    if reply.upper().startswith("NONE"):
        return set()
    if not reply or not re.fullmatch(r"[\d,\s]+", reply):
        return None
    return {int(x) for x in re.findall(r"\d+", reply) if 1 <= int(x) <= n}


def cut_paragraph(paragraph: str, llm: Callable[[str], str]) -> tuple[str, list[str], bool]:
    """(kept text, removed sentences stripped, reply parsed). Paragraphs without a promo marker are kept."""
    parts = split_sentences(paragraph)
    if not "".join(parts).strip() or not has_promo_marker(paragraph):
        return paragraph, [], True
    numbered = [(i, p) for i, p in enumerate(parts, 1) if p.strip()]
    prompt = PROMPT_V2.format(sentences="\n".join(f"{i}. {p.strip()}" for i, p in numbered))
    drop = _parse(llm(prompt), len(parts))
    if drop is None:
        return paragraph, [], False
    kept = "".join(p for i, p in enumerate(parts, 1) if i not in drop)
    return kept, [parts[i - 1].strip() for i in sorted(drop)], True


def cut_text(text: str, llm: Callable[[str], str]) -> tuple[str, dict, list[str]]:
    """Sponsor reads are cut by rule first; the model then sees the rest, paragraph by paragraph."""
    removed, stats = [], dict.fromkeys(STAT_KEYS, 0)
    stats["sentences"] = sum(1 for s in split_sentences(text) if s.strip())

    def drop(sentences: list[str]) -> None:
        removed.extend(sentences)
        stats["sentences_removed"] += len(sentences)
        stats["words_removed"] += sum(len(s.split()) for s in sentences)

    rest, last = [], 0
    for a, b in find_sponsor_blocks(text):
        rest.append(text[last:a])
        drop([s.strip() for s in split_sentences(text[a:b]) if s.strip()])
        stats["sponsor_blocks"] += 1
        last = b
    rest.append(text[last:])

    out = []
    for p in split_paragraphs("".join(rest)):
        kept, gone, ok = cut_paragraph(p, llm)
        out.append(kept)
        drop(gone)
        stats["paragraphs"] += 1
        stats["paragraphs_sent"] += has_promo_marker(p)
        stats["unparsed"] += not ok
    return "".join(out), stats, removed


def merge_stats(path: Path, ep: str, row: dict) -> dict:
    stats = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"episodes": {}}
    stats["episodes"][ep] = row
    stats["total"] = {k: sum(r[k] for r in stats["episodes"].values()) for k in STAT_KEYS}
    path.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    return stats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--episodes", default=",".join(EPISODES))
    args = ap.parse_args()

    from app.db.vector_store import get_llm

    (args.out / "removed").mkdir(parents=True, exist_ok=True)
    todo = [ep for ep in args.episodes.split(",") if not (args.out / f"{ep}.txt").exists()]
    print(f"{len(todo)} episodes to cut -> {args.out}", flush=True)
    model = get_llm(temperature=0.0, seed=42)
    llm = lambda prompt: model.invoke(prompt)  # noqa: E731
    for ep in todo:
        text = (args.source / f"{ep}.txt").read_text(encoding="utf-8")
        cut, row, removed = cut_text(text, llm)
        (args.out / "removed" / f"{ep}.json").write_text(json.dumps(removed, indent=1, ensure_ascii=False) + "\n",
                                                         encoding="utf-8")
        merge_stats(args.out / "stats.json", ep, row)  # before the .txt, so every .txt has its stats
        (args.out / f"{ep}.txt").write_text(cut, encoding="utf-8")
        print(ep, json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
