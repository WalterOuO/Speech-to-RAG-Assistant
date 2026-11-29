"""Episode-grouped cross-validation folds (spec step 4, cross-validation; user decision 2026-11-29).

    python -m eval.acqpod.retrieval.folds freeze

The 27 episodes go into K folds of equal size, with the scored questions balanced across folds
(70 -> 24, 23, 23): episodes are shuffled with SEED, then taken from most to fewest scored questions and
put into the fold with the fewest questions that is not yet full. Only the per-episode question counts
are used, never a score. The result is frozen to FOLDS before any step 4 result is read.
"""
import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

FOLDS = Path("eval/acqpod/frozen/cv_folds.json")
EXCLUDED = Path("eval/acqpod/frozen/excluded.json")
SEED = 20261129
K = 3


def make_folds(counts: dict[str, int], k: int = K, seed: int = SEED) -> list[list[str]]:
    """Episodes split into k equal-size folds with balanced question counts (see module docstring)."""
    if len(counts) % k:
        raise ValueError(f"{len(counts)} episodes do not split into {k} equal folds")
    size = len(counts) // k
    episodes = sorted(counts)
    random.Random(seed).shuffle(episodes)
    episodes.sort(key=lambda e: -counts[e])  # stable: ties keep the shuffled order
    folds, totals = [[] for _ in range(k)], [0] * k
    for e in episodes:
        i = min((i for i in range(k) if len(folds[i]) < size), key=lambda i: (totals[i], i))
        folds[i].append(e)
        totals[i] += counts[e]
    return [sorted(f) for f in folds]


def fold_qids(frozen: dict, i: int, part: str) -> set[str]:
    """The scored qids of fold i ("test") or of all the other folds ("dev")."""
    if part not in ("dev", "test"):
        raise ValueError(f"part must be dev or test, got {part!r}")
    folds = frozen["folds"]
    if part == "test":
        return set(folds[i]["qids"])
    return {q for j, f in enumerate(folds) if j != i for q in f["qids"]}


def load(path: Path = FOLDS) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def freeze(path: Path = FOLDS) -> dict:
    from eval.acqpod.dataset import load_questions

    if path.exists():
        raise SystemExit(f"{path} is frozen; delete it only if no step 4 result has been read")
    excluded = {r["qid"] for r in json.loads(EXCLUDED.read_text(encoding="utf-8"))}
    scored = [q for q in load_questions() if q.qid not in excluded]
    counts = Counter(q.file_name for q in scored)
    folds = make_folds(dict(counts))
    frozen = {"seed": SEED, "k": K, "excluded": sorted(excluded),
              "folds": [{"episodes": f, "qids": sorted(q.qid for q in scored if q.file_name in f)} for f in folds]}
    path.write_text(json.dumps(frozen, indent=2) + "\n", encoding="utf-8")
    return frozen


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=("freeze",))
    ap.parse_args(argv)
    frozen = freeze()
    for i, f in enumerate(frozen["folds"]):
        print(f"fold {i}: {len(f['episodes'])} episodes, {len(f['qids'])} questions")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
