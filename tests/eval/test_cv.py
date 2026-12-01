import json

from eval.acqpod.compare import compare
from eval.acqpod.retrieval.cv import cross_validate, select
from eval.acqpod.retrieval.folds import fold_qids, make_folds

# the 70 scored questions per episode: three episodes with 5, eleven with 3, nine with 2, four with 1
COUNTS = {f"e{i:02d}": n for i, n in enumerate([5] * 3 + [3] * 11 + [2] * 9 + [1] * 4)}


def test_folds_have_nine_episodes_and_balanced_question_counts():
    folds = make_folds(COUNTS, k=3, seed=7)
    assert [len(f) for f in folds] == [9, 9, 9]
    assert sorted(sum(COUNTS[e] for e in f) for f in folds) == [23, 23, 24]
    assert sorted(e for f in folds for e in f) == sorted(COUNTS)


def test_folds_are_deterministic_for_a_seed_and_differ_across_seeds():
    assert make_folds(COUNTS, k=3, seed=7) == make_folds(COUNTS, k=3, seed=7)
    assert make_folds(COUNTS, k=3, seed=7) != make_folds(COUNTS, k=3, seed=8)


def test_fold_qids_splits_dev_and_test():
    frozen = {"folds": [{"episodes": ["a"], "qids": ["q1", "q2"]}, {"episodes": ["b"], "qids": ["q3"]},
                        {"episodes": ["c"], "qids": ["q4"]}]}
    assert fold_qids(frozen, 0, "test") == {"q1", "q2"}
    assert fold_qids(frozen, 0, "dev") == {"q3", "q4"}


def rows(cr, cp, ac=None):
    """Score rows q1..qn from per-question CR and CP lists (AC defaults to 0.5, i.e. unchanged)."""
    return [{"qid": f"q{i}", "context_recall": r, "context_precision": p,
             "answer_correctness": 0.5 if ac is None else ac[i - 1]}
            for i, (r, p) in enumerate(zip(cr, cp), 1)]


def test_compare_only_keeps_the_given_questions():
    old, new = rows([0, 0, 0, 0], [0] * 4), rows([1, 1, 0, 0], [0] * 4)
    report = compare(old, new, "step4", only={"q3", "q4"})
    assert report["metrics"]["context_recall"]["n"] == 2
    assert report["metrics"]["context_recall"]["mean_diff"] == 0
    assert report["subset"] == ["q3", "q4"]


def test_select_keeps_data_opt_when_v1_is_not_adopted():
    base = rows([0.5] * 4, [0.5] * 4)
    runs = {"data_opt": base, "v1": rows([0.4] * 4, [0.5] * 4), "v2": base, "v3": base, "v4": base}
    choice, trail = select(runs)
    assert choice == "data_opt" and trail == ["v1 vs data_opt: keep"]


def test_select_takes_v2_when_only_v2_beats_v1_and_skips_v4():
    runs = {"data_opt": rows([0.5] * 4, [0.5] * 4), "v1": rows([0.6] * 4, [0.5] * 4),
            "v2": rows([0.7] * 4, [0.5] * 4), "v3": rows([0.5] * 4, [0.5] * 4), "v4": rows([1.0] * 4, [1.0] * 4)}
    choice, trail = select(runs)
    assert choice == "v2"
    assert "v4" not in " ".join(trail)  # V4 only counts when V3 beats V1


def test_select_takes_v4_when_v3_beats_v1_and_v4_beats_the_better_of_v2_v3():
    runs = {"data_opt": rows([0.5] * 4, [0.5] * 4), "v1": rows([0.6] * 4, [0.5] * 4),
            "v2": rows([0.7] * 4, [0.5] * 4), "v3": rows([0.8] * 4, [0.5] * 4), "v4": rows([0.9] * 4, [0.5] * 4)}
    choice, trail = select(runs)
    assert choice == "v4" and "v4 vs v3: adopt" in trail


def test_select_on_a_subset_uses_only_those_questions():
    # V1 is better on q1, q2 and worse on q3, q4
    runs = {"data_opt": rows([0.5] * 4, [0.5] * 4), "v1": rows([1, 1, 0, 0], [0.5] * 4)}
    for v in ("v2", "v3", "v4"):
        runs[v] = runs["v1"]
    assert select(runs, only={"q1", "q2"})[0] == "v1"
    assert select(runs, only={"q3", "q4"})[0] == "data_opt"


def test_cross_validate_scores_each_question_once_on_its_test_fold():
    runs = {"data_opt": rows([0.5] * 4, [0.5] * 4), "v1": rows([1, 1, 0, 0], [0.5] * 4)}
    for v in ("v2", "v3", "v4"):
        runs[v] = runs["v1"]
    frozen = {"folds": [{"episodes": ["a"], "qids": ["q1"]}, {"episodes": ["b"], "qids": ["q2", "q3"]},
                        {"episodes": ["c"], "qids": ["q4"]}]}
    out = cross_validate(runs, frozen)
    # fold 0: dev q2..q4 -> v1 mean 0.5-... = (0.5 - 0.5 - 0.5)/3 < 0 -> data_opt; fold 2: dev q1..q3 -> v1
    assert [f["choice"] for f in out["folds"]] == ["data_opt", "data_opt", "v1"]
    cr = out["pooled"]["context_recall"]
    assert cr["n"] == 4
    assert abs(cr["mean_diff"] - (0 + 0 + (0 - 0.5)) / 4) < 1e-9  # only fold 2 changes: q4 0.5 -> 0
    assert out["full"]["choice"] == "data_opt"  # all four questions: v1 mean diff 0
    json.dumps(out)  # serialisable


def test_cross_validate_adds_an_episode_level_interval_when_episodes_are_given():
    runs = {"data_opt": rows([0.5] * 4, [0.5] * 4), "v1": rows([1, 1, 0, 0], [0.5] * 4)}
    for v in ("v2", "v3", "v4"):
        runs[v] = runs["v1"]
    frozen = {"folds": [{"episodes": ["a"], "qids": ["q1"]}, {"episodes": ["b"], "qids": ["q2", "q3"]},
                        {"episodes": ["c"], "qids": ["q4"]}]}
    out = cross_validate(runs, frozen, episode_of={"q1": "a", "q2": "b", "q3": "b", "q4": "c"})
    cr = out["pooled"]["context_recall"]
    assert cr["ci_episode"][0] <= cr["mean_diff"] <= cr["ci_episode"][1]
    assert cr["verdict_episode"] in ("better", "same", "worse")
    assert "ci_episode" not in cross_validate(runs, frozen)["pooled"]["context_recall"]
