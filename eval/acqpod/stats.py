"""Paired comparison of two versions' per-question scores (spec 5.2, docs/evaluation-statistics.md)."""
import math

import numpy as np


def paired(old: dict[str, float], new: dict[str, float]) -> tuple[list[str], list[float], list[float], list[str]]:
    """Questions scored (not NaN/None) in both versions, sorted by qid, plus the qids dropped."""
    ok = lambda v: v is not None and not math.isnan(v)
    qids = sorted(q for q in old.keys() & new.keys() if ok(old[q]) and ok(new[q]))
    dropped = sorted((old.keys() | new.keys()) - set(qids))
    return qids, [old[q] for q in qids], [new[q] for q in qids], dropped


def paired_bootstrap(old: list[float], new: list[float], n_resamples: int = 10_000,
                     seed: int = 0) -> tuple[float, float, float]:
    """Mean of new - old and its 95% percentile bootstrap interval, resampling questions with replacement."""
    if len(old) != len(new) or not old:
        raise ValueError(f"need two equal-length, non-empty score lists (got {len(old)} and {len(new)})")
    diffs = np.asarray(new, dtype=float) - np.asarray(old, dtype=float)
    rng = np.random.default_rng(seed)
    means = diffs[rng.integers(0, len(diffs), size=(n_resamples, len(diffs)))].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(diffs.mean()), float(lo), float(hi)


def episode_bootstrap(old: list[float], new: list[float], episodes: list[str], n_resamples: int = 10_000,
                      seed: int = 0) -> tuple[float, float, float]:
    """Mean of new - old and its 95% percentile bootstrap interval, resampling whole episodes with
    replacement (a cluster bootstrap). Questions of one episode tend to move together, which the
    question-level bootstrap treats as independent, so this interval is the more honest one when they do."""
    if not (len(old) == len(new) == len(episodes)) or not old:
        raise ValueError(f"need equal-length, non-empty lists (got {len(old)}, {len(new)}, {len(episodes)})")
    diffs = np.asarray(new, dtype=float) - np.asarray(old, dtype=float)
    names = sorted(set(episodes))
    sums = np.array([diffs[[e == n for e in episodes]].sum() for n in names])
    counts = np.array([episodes.count(n) for n in names], dtype=float)
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(names), size=(n_resamples, len(names)))
    means = sums[picks].sum(axis=1) / counts[picks].sum(axis=1)  # each resample: the mean over its questions
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(diffs.mean()), float(lo), float(hi)


def verdict(lo: float, hi: float) -> str:
    if lo > 0:
        return "better"
    if hi < 0:
        return "worse"
    return "same"
