"""Score a RAG run with RAGAS on the Groq judge, in budget-checked batches (spec 5.4).

    python -m eval.acqpod.judge.score <run_dir> --metrics retrieval|all [--limit N] [--batch-size N]

Reads <run_dir>/answers.jsonl, writes ragas.jsonl (per question), ragas_meta.json, and on completion
ragas.json / ragas.md. Each question's scores are cached under three keys (see cache.py), so a rerun
after an interruption, a key swap or the next day picks up where it stopped. Exit codes: 2 = no
GROQ_API_KEY, 3 = stopped before a batch because the key's daily budget would not cover it.
"""
import argparse
import asyncio
import json
import math
import os
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .budget import UsageLedger
from .cache import EvalCache, JudgeId, correctness_key, faithfulness_key, retrieval_key

RETRIEVAL = ("context_precision", "context_recall")
GENERATION = ("faithfulness", "answer_correctness")
ALL_METRICS = RETRIEVAL + GENERATION

# (sample, metric names) -> (scores, tokens, requests, judge replies per metric)
EvaluateFn = Callable[[dict, tuple[str, ...]], tuple[dict[str, float], int, int, dict[str, list]]]


@dataclass
class ScoreReport:
    scored: list[str] = field(default_factory=list)
    failures: list[tuple[str, str]] = field(default_factory=list)
    stopped_for_budget: bool = False
    tokens: int = 0
    requests: int = 0
    per_question_tokens: dict[str, int] = field(default_factory=dict)
    per_group_tokens: dict[str, int] = field(default_factory=dict)  # spent this run, per cache group


def _embedding_model() -> str:
    from .groq import EMBEDDING_MODEL

    return EMBEDDING_MODEL


def load_answers(run_dir: Path) -> list[dict]:
    lines = (run_dir / "answers.jsonl").read_text(encoding="utf-8").splitlines()
    return sorted((json.loads(l) for l in lines if l.strip()), key=lambda r: r["qid"])


def _groups(row: dict, reference: str, metrics: str, judge: JudgeId, embedding: str):
    """(group name, metric names, cache key) per independently cached group, in scoring order."""
    contexts = [c["text"] for c in sorted(row["contexts"], key=lambda c: c["rank"])]
    sample = {"user_input": row["question"], "retrieved_contexts": contexts,
              "response": row.get("answer"), "reference": reference}
    groups = [("retrieval", RETRIEVAL, retrieval_key(row["question"], contexts, reference, judge))]
    if metrics == "all":
        if row.get("answer") is None:
            raise ValueError(f"{row['qid']} has no answer; score this run with --metrics retrieval")
        groups.append(("faithfulness", ("faithfulness",),
                       faithfulness_key(row["question"], contexts, row["answer"], judge)))
        groups.append(("answer_correctness", ("answer_correctness",),
                       correctness_key(row["question"], row["answer"], reference, judge, embedding)))
    return sample, groups


def _write_rows(run_dir: Path, rows: dict[str, dict]) -> None:
    text = "".join(json.dumps(rows[q], ensure_ascii=False) + "\n" for q in sorted(rows))
    (run_dir / "ragas.jsonl").write_text(text, encoding="utf-8")


def score_run(run_dir: Path, *, metrics: str, evaluate_fn: EvaluateFn, cache: EvalCache, ledger: UsageLedger,
              fp: str, judge: JudgeId, excluded: frozenset[str], references: dict[str, str],
              batch_size: int = 5, est_tokens_per_question: int = 15000, est_requests_per_question: int = 10,
              limit: int | None = None, now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
              embedding_model: str | None = None) -> ScoreReport:
    if metrics not in ("retrieval", "all"):
        raise ValueError(f"metrics must be 'retrieval' or 'all', not {metrics!r}")
    run_dir = Path(run_dir)
    embedding = embedding_model or _embedding_model()
    todo = [r for r in load_answers(run_dir) if r["qid"] not in excluded][:limit]
    (run_dir / "ragas_meta.json").write_text(json.dumps({
        "judge": asdict(judge), "embedding_model": embedding, "answer_correctness_weights": [0.75, 0.25],
        "metric_set": metrics, "scored_at": now().isoformat()}, indent=2) + "\n", encoding="utf-8")

    report, rows = ScoreReport(), {}
    measured_tokens, measured_requests, measured_n = 0, 0, 0
    for start in range(0, len(todo), batch_size):
        batch = todo[start:start + batch_size]
        per_tok = measured_tokens / measured_n if measured_n else est_tokens_per_question
        per_req = measured_requests / measured_n if measured_n else est_requests_per_question
        if not ledger.can_start_batch(fp, math.ceil(per_req * len(batch)), math.ceil(per_tok * len(batch)), now()):
            report.stopped_for_budget = True
            break
        for row in batch:
            qid = row["qid"]
            sample, groups = _groups(row, references[qid], metrics, judge, embedding)
            scores, usage, replies, q_tokens, q_requests = {}, {}, {}, 0, 0
            for group, names, key in groups:
                entry = cache.get_entry(key)
                if entry is not None:
                    got = entry["scores"]
                    details = entry["details"]
                    usage[group] = {**details.get("usage", {"tokens": None, "requests": None}), "cached": True}
                    replies.update(details.get("judge_replies", {}))
                else:
                    got, g_tokens, g_requests, g_replies = {}, 0, 0, {}
                    for _attempt in range(2):  # a NaN gets one retry
                        got, tokens, requests, g_replies = evaluate_fn(sample, names)
                        g_tokens, g_requests = g_tokens + tokens, g_requests + requests
                        if not any(math.isnan(v) for v in got.values()):
                            break
                    q_tokens, q_requests = q_tokens + g_tokens, q_requests + g_requests
                    report.per_group_tokens[group] = report.per_group_tokens.get(group, 0) + g_tokens
                    usage[group] = {"tokens": g_tokens, "requests": g_requests, "cached": False}
                    replies.update(g_replies)
                    nan = [n for n in names if math.isnan(got.get(n, math.nan))]
                    report.failures += [(qid, n) for n in nan]
                    if not nan:
                        cache.put(key, got, details={"usage": {"tokens": g_tokens, "requests": g_requests},
                                                     "judge_replies": g_replies})
                scores.update({n: (None if math.isnan(got.get(n, math.nan)) else got[n]) for n in names})
            if q_requests:
                measured_tokens, measured_requests, measured_n = (measured_tokens + q_tokens,
                                                                  measured_requests + q_requests, measured_n + 1)
            report.tokens += q_tokens
            report.requests += q_requests
            report.per_question_tokens[qid] = q_tokens
            report.scored.append(qid)
            rows[qid] = {"qid": qid, **scores, "usage": usage, "judge_replies": replies}
            _write_rows(run_dir, rows)
    return report


def summarize(run_dir: Path, excluded: frozenset[str]) -> dict:
    run_dir = Path(run_dir)
    rows = [json.loads(l) for l in (run_dir / "ragas.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    meta_path = run_dir / "ragas_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    summary = {"metrics": {}, "failures": [], "excluded": sorted(excluded), "n_rows": len(rows), **meta}
    for m in ALL_METRICS:
        values = [r[m] for r in rows if r.get(m) is not None]
        if any(m in r for r in rows):
            summary["metrics"][m] = {"mean": sum(values) / len(values) if values else None, "n": len(values)}
            summary["failures"] += [[r["qid"], m] for r in rows if m in r and r[m] is None]
    (run_dir / "ragas.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    lines = [f"# RAGAS scores: {run_dir.name}", "",
             f"Judge: {meta.get('judge')}  ", f"Embedding: {meta.get('embedding_model')}, "
             f"Answer Correctness weights {meta.get('answer_correctness_weights')}  ",
             f"Scored at: {meta.get('scored_at')}", "", "| metric | mean | n |", "|---|---|---|"]
    lines += [f"| {m} | {s['mean']:.4f} | {s['n']} |" if s["mean"] is not None else f"| {m} | - | 0 |"
              for m, s in summary["metrics"].items()]
    lines += ["", f"Excluded questions ({len(excluded)}): {', '.join(sorted(excluded)) or 'none'}",
              f"Failed scores ({len(summary['failures'])}): "
              + (", ".join(f"{q} {m}" for q, m in summary["failures"]) or "none"), ""]
    (run_dir / "ragas.md").write_text("\n".join(lines), encoding="utf-8")
    return summary


def ragas_evaluate_fn(api_key: str, ledger: UsageLedger, fp: str) -> EvaluateFn:
    """The real judge: the four metrics on one Groq client, awaited one at a time on one event loop."""
    import httpx
    import openai

    from .budget import GroqMeter
    from .groq import make_client, make_embeddings, make_judge, make_metrics

    loop = asyncio.new_event_loop()
    meter = GroqMeter(ledger, fp, clock=lambda: datetime.now(timezone.utc))
    metrics = make_metrics(make_judge(make_client(api_key, event_hooks=meter.hooks())), make_embeddings())
    args = {"context_precision": ("user_input", "reference", "retrieved_contexts"),
            "context_recall": ("user_input", "retrieved_contexts", "reference"),
            "faithfulness": ("user_input", "response", "retrieved_contexts"),
            "answer_correctness": ("user_input", "response", "reference")}

    async def one(sample, names):
        out, replies = {}, {}
        for name in names:  # sequential: never more than one request in flight
            start = len(meter.replies)
            try:
                result = await metrics[name].ascore(**{a: sample[a] for a in args[name]})
                out[name] = float(result.value) if result.value is not None else math.nan
            except (openai.APIError, httpx.HTTPError):
                raise  # quota, network or server trouble stops the run; the cache keeps finished work
            except Exception as e:  # the judge's reply could not be parsed into a score
                print(f"  {name}: unscorable reply ({type(e).__name__}: {e})", file=sys.stderr)
                out[name] = math.nan
            replies[name] = meter.replies[start:]  # the judge's verdicts and reasons behind this score
        return out, replies

    def evaluate(sample, names):
        tokens, requests = meter.tokens, meter.requests
        out, replies = loop.run_until_complete(one(sample, names))
        return out, meter.tokens - tokens, meter.requests - requests, replies

    return evaluate


def main(argv: list[str]) -> int:
    from eval.acqpod.dataset import load_questions
    from eval.acqpod.exclusions import load_excluded

    from .groq import judge_id, key_fingerprint

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--metrics", choices=("retrieval", "all"), required=True)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--batch-size", type=int, default=5)
    a = ap.parse_args(argv)
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        print("GROQ_API_KEY is not set: add GROQ_API_KEY=<your key> to .env in the repo root")
        return 2
    fp, ledger, excluded = key_fingerprint(api_key), UsageLedger(), load_excluded()
    report = score_run(a.run_dir, metrics=a.metrics, evaluate_fn=ragas_evaluate_fn(api_key, ledger, fp),
                       cache=EvalCache(), ledger=ledger, fp=fp, judge=judge_id(), excluded=excluded,
                       references={q.qid: q.human_answer for q in load_questions()},
                       batch_size=a.batch_size, limit=a.limit)
    per_q = ", ".join(f"{q}={t}" for q, t in report.per_question_tokens.items())
    print(f"scored {len(report.scored)} questions; this run used {report.tokens} tokens in "
          f"{report.requests} requests ({per_q}); failures: {report.failures or 'none'}")
    print("tokens spent this run per group: "
          + (", ".join(f"{g}={t}" for g, t in report.per_group_tokens.items()) or "none (all cached)"))
    requests, tokens = ledger.used_today(fp, datetime.now(timezone.utc))
    print(f"key {fp} today (UTC): {requests}/{ledger.limits.rpd} requests, {tokens}/{ledger.limits.tpd} tokens; "
          f"remaining {ledger.limits.rpd - requests} requests, {ledger.limits.tpd - tokens} tokens")
    if report.stopped_for_budget:
        print("stopped before the next batch: today's remaining budget for this key would not cover it. "
              "Swap GROQ_API_KEY in .env or wait for the daily reset, then rerun the same command.")
        return 3
    summary = summarize(a.run_dir, excluded)
    print(json.dumps(summary["metrics"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
