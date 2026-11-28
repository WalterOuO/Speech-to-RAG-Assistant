"""Question exclusions (spec 5.3): the user decides each drafted flag, then the list is frozen.

    python -m eval.acqpod.exclusions freeze
"""
import json
import sys
from pathlib import Path

PROPOSAL = Path("eval/results/01-setup/exclusion_proposal.json")
FROZEN = Path("eval/acqpod/frozen/excluded.json")


def freeze(proposal: list[dict]) -> list[dict]:
    """The questions the user marked `exclude: true`; every question must be decided (true/false)."""
    undecided = [p["qid"] for p in proposal if not isinstance(p.get("exclude"), bool)]
    if undecided:
        raise ValueError(f"set exclude to true or false for: {', '.join(undecided)}")
    return [{"qid": p["qid"], "flags": p["flags"], "reason": p["reason"]} for p in proposal if p["exclude"]]


def load_excluded(path: Path = FROZEN) -> frozenset[str]:
    return frozenset(e["qid"] for e in json.loads(path.read_text(encoding="utf-8")))


def main(argv: list[str]) -> int:
    if argv != ["freeze"]:
        print(__doc__)
        return 2
    if FROZEN.exists():
        print(f"{FROZEN} already exists; the exclusion list is frozen and is not overwritten")
        return 1
    try:
        excluded = freeze(json.loads(PROPOSAL.read_text(encoding="utf-8")))
    except ValueError as e:
        print(e)
        return 1
    FROZEN.parent.mkdir(parents=True, exist_ok=True)
    FROZEN.write_text(json.dumps(excluded, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"froze {len(excluded)} excluded questions: {', '.join(e['qid'] for e in excluded)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
