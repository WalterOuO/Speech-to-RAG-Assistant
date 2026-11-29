import math
import random

import pytest

from eval.acqpod.stats import episode_bootstrap, paired, paired_bootstrap, verdict


def test_episode_bootstrap_mean_is_the_question_mean():
    old, new = [0.0, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0]
    mean, lo, hi = episode_bootstrap(old, new, ["a", "a", "b", "c"])
    assert mean == pytest.approx(0.25)
    assert lo <= mean <= hi


def test_episode_bootstrap_constant_shift_has_no_spread():
    mean, lo, hi = episode_bootstrap([0.2] * 6, [0.5] * 6, ["a", "a", "b", "b", "c", "c"])
    assert (mean, lo, hi) == pytest.approx((0.3, 0.3, 0.3))


def test_episode_bootstrap_is_wider_when_an_episode_moves_together():
    # every question of an episode moves the same way: resampling questions treats them as independent
    groups = [e for e in "abcdefghij" for _ in range(5)]
    diffs = {e: (1.0 if i % 2 else -1.0) for i, e in enumerate("abcdefghij")}
    old = [0.0] * len(groups)
    new = [diffs[g] for g in groups]
    _, q_lo, q_hi = paired_bootstrap(old, new)
    _, e_lo, e_hi = episode_bootstrap(old, new, groups)
    assert e_hi - e_lo > 1.5 * (q_hi - q_lo)


def test_episode_bootstrap_deterministic_by_seed_and_checks_lengths():
    args = ([0.1, 0.4, 0.3], [0.5, 0.2, 0.9], ["a", "b", "c"])
    assert episode_bootstrap(*args, seed=3) == episode_bootstrap(*args, seed=3)
    with pytest.raises(ValueError):
        episode_bootstrap([0.1], [0.2, 0.3], ["a", "b"])


def test_bootstrap_constant_shift():
    old = [random.Random(i).random() for i in range(20)]
    new = [x + 0.1 for x in old]
    mean, lo, hi = paired_bootstrap(old, new)
    assert mean == pytest.approx(0.1, abs=1e-9)
    assert lo == pytest.approx(0.1, abs=1e-9) and hi == pytest.approx(0.1, abs=1e-9)


def test_bootstrap_deterministic_by_seed():
    old = [0.1, 0.5, 0.9, 0.3, 0.7]
    new = [0.2, 0.4, 1.0, 0.6, 0.7]
    assert paired_bootstrap(old, new, seed=7) == paired_bootstrap(old, new, seed=7)
    _, lo, hi = paired_bootstrap(old, new, seed=7)
    assert lo < hi


def test_bootstrap_rejects_mismatched_or_empty():
    with pytest.raises(ValueError):
        paired_bootstrap([0.1, 0.2], [0.1])
    with pytest.raises(ValueError):
        paired_bootstrap([], [])


def test_verdict_thresholds():
    assert verdict(0.01, 0.05) == "better"
    assert verdict(-0.05, -0.01) == "worse"
    assert verdict(-0.01, 0.05) == "same"
    assert verdict(0.0, 0.05) == "same"


def test_paired_drops_missing_and_nan():
    old = {"q01": 0.1, "q02": 0.2, "q04": math.nan, "q05": 0.5}
    new = {"q01": 0.3, "q02": 0.2, "q03": 0.9, "q04": 0.4, "q05": 0.6}
    qids, o, n, dropped = paired(old, new)
    assert qids == ["q01", "q02", "q05"]
    assert (o, n) == ([0.1, 0.2, 0.5], [0.3, 0.2, 0.6])
    assert dropped == ["q03", "q04"]
