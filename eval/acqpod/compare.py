"""Compare two scored runs and apply the adoption rule (spec 5.2).

    python -m eval.acqpod.compare <old_run_dir> <new_run_dir> --out <dir> [--rule retrieval|asr|step4]
"""
import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from .stats import paired, paired_bootstrap, verdict

METRICS = ("context_recall", "context_precision", "answer_correctness", "faithfulness")


@dataclass(frozen=True)
class Decision:
    action: str  # adopt | keep | needs_answers
    rule: str    # the spec 5.2 rule it rests on


def decide(recall: str, precision: str, correctness: str | None) -> Decision:
    """Spec 5.2: Context Recall better (1), or recall same and Context Precision better (2), and then
    Answer Correctness not worse (3); otherwise keep the simpler version (4)."""
    if recall == "better":
        rule = "1"
    elif recall == "same" and precision == "better":
        rule = "2"
    else:
        return Decision("keep", "4")
    if correctness is None:
        return Decision("needs_answers", rule)
    if correctness == "worse":
        return Decision("keep", "3")
    return Decision("adopt", rule)


def guard(recall: str, correctness: str | None) -> Decision:
    """Step 3 RAG guard (rule 2): adopt only if neither Context Recall nor Answer Correctness is
    significantly worse than baseline."""
    if recall == "worse" or correctness == "worse":
        return Decision("keep", "guard")
    if correctness is None:
        return Decision("needs_answers", "guard")
    return Decision("adopt", "guard")


STEP4_TOLERANCE = 0.025


def decide_step4(recall_diff: float, precision_diff: float, correctness: str | None) -> Decision:
    """Spec step 4 (no significance required): Context Recall or Context Precision improves on average,
    the other drops by at most STEP4_TOLERANCE on average, and Answer Correctness is not significantly
    worse."""
    if correctness == "worse":
        return Decision("keep", "step4")
    improved = recall_diff > 0 or precision_diff > 0
    if not improved or min(recall_diff, precision_diff) < -STEP4_TOLERANCE - 1e-12:
        return Decision("keep", "step4")
    if correctness is None:
        return Decision("needs_answers", "step4")
    return Decision("adopt", "step4")


def _load(run_dir: Path) -> list[dict]:
    text = (run_dir / "ragas.jsonl").read_text(encoding="utf-8")
    return [json.loads(l) for l in text.splitlines() if l.strip()]


def compare(old_rows: list[dict], new_rows: list[dict], rule: str = "retrieval",
            only: set[str] | None = None) -> dict:
    """`only`: compare just these qids (a cross-validation fold); None compares every question."""
    if only is not None:
        old_rows = [r for r in old_rows if r["qid"] in only]
        new_rows = [r for r in new_rows if r["qid"] in only]
    out = {"metrics": {}, "subset": None if only is None else sorted(only)}
    for m in METRICS:
        old = {r["qid"]: r.get(m) for r in old_rows if m in r}
        new = {r["qid"]: r.get(m) for r in new_rows if m in r}
        if not old or not new:
            continue
        qids, o, n, dropped = paired(old, new)
        mean, lo, hi = paired_bootstrap(o, n)
        diffs = sorted(zip(qids, [b - a for a, b in zip(o, n)]), key=lambda x: x[1])
        out["metrics"][m] = {"mean_diff": mean, "ci": [lo, hi], "ci_width": hi - lo, "n": len(qids),
                             "verdict": verdict(lo, hi), "dropped": dropped,
                             "most_improved": [q for q, d in reversed(diffs[-5:]) if d > 0],
                             "most_worsened": [q for q, d in diffs[:5] if d < 0]}
    v = {m: s["verdict"] for m, s in out["metrics"].items()}
    if rule == "asr":
        d = guard(v.get("context_recall", "same"), v.get("answer_correctness"))
    elif rule == "step4":
        diff = {m: s["mean_diff"] for m, s in out["metrics"].items()}
        d = decide_step4(diff.get("context_recall", 0.0), diff.get("context_precision", 0.0),
                         v.get("answer_correctness"))
    else:
        d = decide(v.get("context_recall", "same"), v.get("context_precision", "same"), v.get("answer_correctness"))
    out["rule_set"] = rule
    out["decision"] = asdict(d)
    return out


def _markdown(old_dir: Path, new_dir: Path, report: dict) -> str:
    prefix = {"asr": "第 3 步 RAG 護欄：", "step4": "第 4 步採用規則（不要求顯著）："}.get(report.get("rule_set"), "")
    lines = [f"# {prefix}{old_dir.name} → {new_dir.name}", "",
             "| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |",
             "|---|---|---|---|---|---|---|"]
    for m, s in report["metrics"].items():
        lo, hi = s["ci"]
        lines.append(f"| {m} | {s['mean_diff']:+.4f} | [{lo:+.4f}, {hi:+.4f}] | {s['ci_width']:.4f} | {s['n']} "
                     f"| {s['verdict']} | {', '.join(s['dropped']) or '-'} |")
    lines.append("")
    for m, s in report["metrics"].items():
        lines.append(f"- {m}: most improved {', '.join(s['most_improved']) or '-'}; "
                     f"most worsened {', '.join(s['most_worsened']) or '-'}")
    d = report["decision"]
    basis = {"guard": "step 3 RAG guard",
             "step4": f"step 4 rule: CR or CP mean up, the other down <= {STEP4_TOLERANCE}, AC not significantly "
                      "worse; no significance required"}.get(d["rule"], f"spec 5.2 rule {d['rule']}")
    lines += ["", f"**Decision: {d['action']}** ({basis}; rules fixed before the experiment)", ""]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("old", type=Path)
    ap.add_argument("new", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--rule", choices=("retrieval", "asr", "step4"), default="retrieval",
                    help="retrieval: spec 5.2 rules (default); asr: step 3 RAG guard; step4: step 4 rule")
    ap.add_argument("--fold", type=int, help="compare only a cross-validation fold (eval/acqpod/frozen/cv_folds.json)")
    ap.add_argument("--part", choices=("dev", "test"), default="dev", help="with --fold: its dev or test questions")
    a = ap.parse_args(argv)
    only = None
    if a.fold is not None:
        from .retrieval import folds
        only = folds.fold_qids(folds.load(), a.fold, a.part)
    report = compare(_load(a.old), _load(a.new), a.rule, only)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "comparison.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (a.out / "comparison.md").write_text(_markdown(a.old, a.new, report), encoding="utf-8")
    print(_markdown(a.old, a.new, report))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
