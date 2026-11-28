"""Hit judgment: does a retrieved chunk contain a question's evidence?

Evidence spans are character ranges of the reference transcript, but the index holds ASR chunks, so a
span is matched by token coverage (shared `tokens()` normalization, multiplicity-aware, order-free),
which does not depend on where the ASR chunks happen to be cut.
"""
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from eval.acqpod.asr.metrics import tokens

FROZEN = Path("eval/acqpod/frozen")


@dataclass(frozen=True)
class Span:
    """One evidence passage: `text` is reference[start:end] of episode `file_name`. Spans sharing a
    `group` are alternative wordings of the same fact; a question needs one span from every group."""
    qid: str
    file_name: str
    group: int
    text: str
    start: int
    end: int


def coverage(span_text: str, chunk_text: str) -> float:
    """Share of the span's tokens found in the chunk: sum_w min(span[w], chunk[w]) / |span|."""
    span = Counter(t.lower for t in tokens(span_text))
    if not span:
        return 0.0
    chunk = Counter(t.lower for t in tokens(chunk_text))
    return sum(min(n, chunk[w]) for w, n in span.items()) / sum(span.values())


def first_hit_rank(groups: list[list[Span]], retrieved: list[tuple[str, str]], threshold: float) -> int | None:
    """Smallest rank r (1-based) such that within the top r, every group has a span covered >= threshold
    by some chunk of the same episode. `retrieved` is [(file_name, chunk_text)] in rank order."""
    if not groups:
        raise ValueError("question has no evidence groups")
    # rank at which each group is first satisfied
    first = []
    for group in groups:
        rank = next((r for r, (ep, text) in enumerate(retrieved, start=1)
                     if any(s.file_name == ep and coverage(s.text, text) >= threshold for s in group)), None)
        if rank is None:
            return None
        first.append(rank)
    return max(first)


def retrieval_summary(ranks: dict[str, int | None], ks=(1, 3, 5)) -> dict:
    """hit@k and MRR over questions; a miss (None) has reciprocal rank 0."""
    n = len(ranks)
    out = {"n": n}
    for k in ks:
        out[f"hit@{k}"] = sum(r is not None and r <= k for r in ranks.values()) / n
    out["mrr"] = sum(1 / r for r in ranks.values() if r is not None) / n
    return out


def load_evidence(path: Path = FROZEN / "evidence.jsonl") -> dict[str, list[list[Span]]]:
    """{qid: [group 0 spans, group 1 spans, ...]}, groups ordered by group number."""
    by_q: dict[str, dict[int, list[Span]]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            s = Span(**json.loads(line))
            by_q.setdefault(s.qid, {}).setdefault(s.group, []).append(s)
    return {q: [groups[g] for g in sorted(groups)] for q, groups in by_q.items()}


def load_config(path: Path = FROZEN / "config.json") -> dict:
    """Frozen eval settings: hit_threshold, judge_prompt, judge_votes (added as each is frozen)."""
    return json.loads(path.read_text(encoding="utf-8"))
