"""Step 4 cross-validation: the selection rule applied on each fold's dev questions, scored on its test
questions (spec step 4, cross-validation).

    python -m eval.acqpod.retrieval.cv --data-opt eval/results/02-baseline --variants eval/results/04-retrieval/rag \
        --out eval/results/04-retrieval/reports/cv

Reads <data-opt>/ragas.jsonl and <variants>/v1..v4/ragas.jsonl; every run must be scored on all questions.
Writes cv.json and cv.md: each fold's choice and the trail of comparisons behind it, the pooled test
estimate (every scored question once, on the fold where it was a test question), and the choice on all
questions (the one that goes to the product).
"""
import argparse
import json
import sys
from pathlib import Path

from eval.acqpod.compare import METRICS, _load, compare
from eval.acqpod.retrieval import folds as folds_mod
from eval.acqpod.stats import episode_bootstrap, paired, paired_bootstrap, verdict


def select(runs: dict[str, list[dict]], only: set[str] | None = None) -> tuple[str, list[str]]:
    """The step 4 choice on the given questions: data_opt, v1, v2, v3 or v4, plus the comparisons made."""
    trail = []

    def adopted(old: str, new: str) -> bool:
        action = compare(runs[old], runs[new], "step4", only)["decision"]["action"]
        trail.append(f"{new} vs {old}: {action}")
        return action == "adopt"

    def gain(old: str, new: str) -> float:
        m = compare(runs[old], runs[new], "step4", only)["metrics"]
        return m["context_recall"]["mean_diff"] + m["context_precision"]["mean_diff"]

    if not adopted("data_opt", "v1"):
        return "data_opt", trail
    ok2, ok3 = adopted("v1", "v2"), adopted("v1", "v3")
    if not (ok2 or ok3):
        return "v1", trail
    if not ok3:
        return "v2", trail  # V4 only counts when V3 beats V1
    # the better of V2 and V3: adopted over the other; if neither, the larger CR + CP mean gain
    if adopted("v2", "v3"):
        better = "v3"
    elif adopted("v3", "v2"):
        better = "v2"
    else:
        better = "v3" if gain("v2", "v3") > 0 else "v2"
    choice = better if ok2 and ok3 else "v3"
    if adopted(better, "v4"):
        choice = "v4"
    return choice, trail


def cross_validate(runs: dict[str, list[dict]], frozen: dict, episode_of: dict[str, str] | None = None) -> dict:
    """`episode_of` (qid -> episode) adds an episode-level bootstrap interval next to the question-level one."""
    out = {"folds": [], "pooled": {}}
    pairs = {m: ([], [], []) for m in METRICS}
    for i, fold in enumerate(frozen["folds"]):
        dev, test = folds_mod.fold_qids(frozen, i, "dev"), folds_mod.fold_qids(frozen, i, "test")
        choice, trail = select(runs, dev)
        test_report = compare(runs["data_opt"], runs[choice], "step4", test)
        out["folds"].append({"test_episodes": fold["episodes"], "n_test": len(test), "n_dev": len(dev),
                             "choice": choice, "trail": trail,
                             "test_mean_diff": {m: s["mean_diff"] for m, s in test_report["metrics"].items()}})
        for m in METRICS:
            old = {r["qid"]: r.get(m) for r in runs["data_opt"] if r["qid"] in test}
            new = {r["qid"]: r.get(m) for r in runs[choice] if r["qid"] in test}
            qids, o, n, _ = paired(old, new)
            pairs[m][0].extend(o)
            pairs[m][1].extend(n)
            pairs[m][2].extend(qids)
    for m, (o, n, qids) in pairs.items():
        if o:
            mean, lo, hi = paired_bootstrap(o, n)
            out["pooled"][m] = {"mean_diff": mean, "ci": [lo, hi], "n": len(o), "verdict": verdict(lo, hi)}
            if episode_of is not None:
                _, elo, ehi = episode_bootstrap(o, n, [episode_of[q] for q in qids])
                out["pooled"][m].update(ci_episode=[elo, ehi], verdict_episode=verdict(elo, ehi))
    every = {q for f in frozen["folds"] for q in f["qids"]}
    choice, trail = select(runs, every)
    out["full"] = {"choice": choice, "trail": trail}
    return out


def _markdown(report: dict) -> str:
    lines = ["# 第 4 步交叉驗證（依集數 3 組）", "",
             "| 測試組 | 開發題數 | 測試題數 | 開發集上選出 | " + " | ".join(f"測試集 {m}" for m in METRICS) + " |",
             "|---|---|---|---|" + "---|" * len(METRICS)]
    for i, f in enumerate(report["folds"]):
        cells = " | ".join(f"{f['test_mean_diff'].get(m, float('nan')):+.4f}" for m in METRICS)
        lines.append(f"| {i} | {f['n_dev']} | {f['n_test']} | {f['choice']} | {cells} |")
    lines += ["", "**交叉驗證的估計**（3 組測試題合起來，每題一次；相對 data_opt）", "",
              "| metric | mean diff | 95% CI（以題目重抽） | 95% CI（以集數重抽） | n |", "|---|---|---|---|---|"]
    for m, s in report["pooled"].items():
        ep = (f"[{s['ci_episode'][0]:+.4f}, {s['ci_episode'][1]:+.4f}]" if "ci_episode" in s else "-")
        lines.append(f"| {m} | {s['mean_diff']:+.4f} | [{s['ci'][0]:+.4f}, {s['ci'][1]:+.4f}] | {ep} | {s['n']} |")
    lines += ["", "同一集的題目常一起變好或變差，以集數重抽的區間比較寬，也比較誠實。"]
    lines += ["", f"**全部題目選出（上產品）：{report['full']['choice']}**（{'; '.join(report['full']['trail'])}）", "",
              "各組的比較過程：", ""]
    lines += [f"- 第 {i} 組當測試：{'; '.join(f['trail'])}" for i, f in enumerate(report["folds"])]
    lines += ["", "三組的開發集互相重疊，三組選出同一個變體不是三個獨立的證據。", ""]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-opt", type=Path, required=True)
    ap.add_argument("--variants", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    runs = {"data_opt": _load(a.data_opt), **{v: _load(a.variants / v) for v in ("v1", "v2", "v3", "v4")}}
    from eval.acqpod.dataset import load_questions

    report = cross_validate(runs, folds_mod.load(), {q.qid: q.file_name for q in load_questions()})
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "cv.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (a.out / "cv.md").write_text(_markdown(report), encoding="utf-8")
    print(_markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
