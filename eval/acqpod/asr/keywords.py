"""Answer keywords: validate the draft against human_answer, then freeze it once the user has confirmed it.

Every keyword must be a contiguous span of its question's human_answer after the keyword normalization
(`metrics.keyword_tokens`: `tokens` with numbers unified). That stops keywords from leaking in from the transcripts.

    python -m eval.acqpod.asr.keywords freeze
"""
import argparse
import json
import sys
from pathlib import Path

from eval.acqpod.asr.metrics import keyword_tokens, phrase_in
from eval.acqpod.dataset import load_questions

DRAFT_KEYWORDS = Path("eval/results/03-asr/answer_keywords_draft.json")
# same path as score.FROZEN_KEYWORDS; defined here so this module does not depend on score.py
FROZEN_KEYWORDS = Path("eval/acqpod/frozen/answer_keywords.json")


def _norm(text: str) -> list[str]:
    return [t.lower for t in keyword_tokens(text)]


def _contains(haystack: list[str], needle: list[str]) -> bool:
    # the same matcher the scoring uses, so a keyword valid here is matched the same way there
    return phrase_in(haystack, needle)


def validate_keywords(draft: list[dict], answers: dict[str, str]) -> list[str]:
    """All problems with the draft; an empty list means it passes."""
    errors = []
    for item in draft:
        qid = item.get("qid")
        if qid not in answers:
            errors.append(f"{qid}: unknown qid")
            continue
        keywords = item.get("keywords") or []
        if not keywords:
            errors.append(f"{qid}: keywords are empty")
            continue
        answer = _norm(answers[qid])
        for kw in keywords:
            k = _norm(kw)
            if not k or not _contains(answer, k):
                errors.append(f"{qid}: keyword {kw!r} is not a span of human_answer")
    return errors


def load_answers() -> dict[str, str]:
    return {q.qid: q.human_answer for q in load_questions()}


def freeze(draft_path: Path, out: Path) -> int:
    if out.exists():
        print(f"{out} already exists; not overwriting")
        return 1
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    errors = validate_keywords(draft, load_answers())
    if errors:
        print(f"{len(errors)} error(s) in {draft_path}; nothing written:")
        for e in errors:
            print(f"  {e}")
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"froze {len(draft)} questions, {sum(len(d['keywords']) for d in draft)} keywords -> {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze", help="validate the draft and write the frozen keyword file")
    f.add_argument("--draft", type=Path, default=DRAFT_KEYWORDS)
    f.add_argument("--out", type=Path, default=FROZEN_KEYWORDS)
    args = p.parse_args(argv)
    return freeze(args.draft, args.out)


if __name__ == "__main__":
    sys.exit(main())
