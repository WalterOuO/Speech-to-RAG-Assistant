"""Answer Correctness for responses with no statements (post-hoc revision, step 3).

    python -m eval.acqpod.judge.refusal_fix <run_dir>...   # rewrite ragas.jsonl / ragas.json / ragas.md in place

RAGAS 0.4.4's AnswerCorrectness sets factuality to 1.0 ("assume perfect match") when no statements can be
extracted from the response. qwen's refusal ("The answer cannot be found in the documents.") often yields
no statements, so the same refusal scored about 0.87 or about 0.12 depending on how the judge split it.
Rule: when the response has no statements but the reference has some, factuality is 0, so the score is the
similarity part only: raw - w_factuality / (w_factuality + w_similarity) * 1.0. No judge call is needed.

The cache keeps RAGAS's raw score; rows carry the fixed `answer_correctness`, the raw one as
`answer_correctness_ragas`, and `answer_correctness_fix`. Fixing is idempotent.
"""
import json
import sys
from pathlib import Path

from .groq import AC_WEIGHTS

FIX = "no_response_statements"


def fix_row(row: dict) -> dict:
    raw = row.get("answer_correctness_ragas", row.get("answer_correctness"))
    replies = (row.get("judge_replies") or {}).get("answer_correctness") or []
    if raw is None or len(replies) < 2 or not all(isinstance(r, dict) for r in replies[:2]):
        return row
    response, reference = replies[0].get("statements"), replies[1].get("statements")
    if response is None or response or not reference:
        return row
    row["answer_correctness_ragas"] = raw
    row["answer_correctness"] = max(0.0, raw - AC_WEIGHTS[0] / sum(AC_WEIGHTS))
    row["answer_correctness_fix"] = FIX
    return row


def fix_run(run_dir: Path, excluded: frozenset[str]) -> list[str]:
    """Apply fix_row to every row of the run, rewrite its summary, and return the qids that were fixed."""
    from .score import summarize

    run_dir = Path(run_dir)
    path = run_dir / "ragas.jsonl"
    rows = [fix_row(json.loads(l)) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    summarize(run_dir, excluded)
    return sorted(r["qid"] for r in rows if r.get("answer_correctness_fix") == FIX)


def main(argv: list[str]) -> int:
    from eval.acqpod.exclusions import load_excluded

    if not argv:
        print(__doc__)
        return 2
    excluded = load_excluded()
    for run_dir in argv:
        print(f"{run_dir}: fixed {', '.join(fix_run(Path(run_dir), excluded)) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
