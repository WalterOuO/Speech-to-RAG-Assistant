import math
import random

import pytest

from eval.acqpod.stats import paired, paired_bootstrap, verdict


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
