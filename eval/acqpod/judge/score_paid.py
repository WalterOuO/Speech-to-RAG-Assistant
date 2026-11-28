"""Score RAG runs with RAGAS on the paid Groq key, many questions at once (spec 5.4).

    python -m eval.acqpod.judge.score_paid probe                       # one request; print the key's limits
    python -m eval.acqpod.judge.score_paid <run_dir>... --metrics retrieval|all [--workers N] [--rpm N] [--tpm N]

The free-tier scorer (score.py) stays as it is: free keys, daily budgets, one request in flight. This one
uses only the paid key (groq.PAID_KEY_ENV) and has no daily budget. Each of the --workers judges one
question at a time on its own Groq client, so up to N questions are judged at once; requests are paced
under --rpm / --tpm, and a 429 is retried by the openai client (honouring retry-after). The cache, the
row format (ragas.jsonl, ragas_meta.json, ragas.json, ragas.md) and the score lock are the free scorer's,
so the two scorers' results are interchangeable and either can resume the other's run. A question whose
judge call still fails is left unscored and uncached; rerun the same command to fill it in.
Usage is recorded per day in eval/results/groq_usage_paid.json. Exit codes: 2 = no paid key, 4 = some
scores failed.
"""
import argparse
import json
import math
import queue
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .budget import Limits, UsageLedger
from .cache import EvalCache, JudgeId
from .refusal_fix import fix_row
from .score import (GENERATION, EvaluateFn, GroupUsage, ScoreReport, ScorerLock, _groups, _write_rows,
                    groq_cache_line, load_answers)

PAID_USAGE_PATH = Path("eval/results/groq_usage_paid.json")


class LockedLedger(UsageLedger):
    """A UsageLedger the workers' threads can share."""

    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self._lock = threading.Lock()

    def record(self, fp, tokens, now, **kw):
        with self._lock:
            super().record(fp, tokens, now, **kw)

    def wait_seconds(self, fp, now, next_tokens):
        with self._lock:
            return super().wait_seconds(fp, now, next_tokens)


def score_run_paid(run_dir: Path, *, metrics: str, evaluators: list[EvaluateFn], cache: EvalCache,
                   judge: JudgeId, excluded: frozenset[str], references: dict[str, str],
                   now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
                   embedding_model: str | None = None) -> ScoreReport:
    """Score the run's questions, one question per free evaluator at a time."""
    if metrics not in ("retrieval", "all"):
        raise ValueError(f"metrics must be 'retrieval' or 'all', not {metrics!r}")
    if embedding_model is None:
        from .groq import EMBEDDING_MODEL as embedding_model
    run_dir = Path(run_dir)
    todo = [r for r in load_answers(run_dir) if r["qid"] not in excluded]
    (run_dir / "ragas_meta.json").write_text(json.dumps({
        "judge": {**judge.__dict__}, "embedding_model": embedding_model, "answer_correctness_weights": [0.75, 0.25],
        "metric_set": metrics, "scored_at": now().isoformat()}, indent=2) + "\n", encoding="utf-8")

    report, rows, lock = ScoreReport(), {}, threading.Lock()
    idle: queue.Queue = queue.Queue()
    for fn in evaluators:
        idle.put(fn)

    def score_question(row) -> None:
        qid = row["qid"]
        sample, groups = _groups(row, references[qid], metrics, judge, embedding_model)
        scores, usage, replies, q_tokens, q_requests, failed = {}, {}, {}, 0, 0, []
        empty = metrics == "all" and not (row.get("answer") or "").strip()
        if empty:  # a generation failure, not a judging one: never sent, never retried, reported apart
            groups = [g for g in groups if g[0] == "retrieval"]
            scores.update({n: None for n in GENERATION})
            failed += [(qid, n) for n in GENERATION]
        for group, names, key in groups:
            with lock:
                entry = cache.get_entry(key)
            if entry is not None:
                got, details = entry["scores"], entry["details"]
                usage[group] = {**details.get("usage", {"tokens": None, "requests": None}), "cached": True}
                replies.update(details.get("judge_replies", {}))
            else:
                got, g, error = {}, GroupUsage(), None
                fn = idle.get()
                try:
                    for _attempt in range(2):  # a NaN gets one retry
                        got = g.add(fn(sample, names))
                        if not any(math.isnan(v) for v in got.values()):
                            break
                except Exception as e:  # still failing after the client's own retries: leave it for a rerun
                    error, got = f"{type(e).__name__}: {e}", {}
                    print(f"  {qid} {group}: judge error ({error})", file=sys.stderr)
                finally:
                    idle.put(fn)
                q_tokens, q_requests = q_tokens + g.tokens, q_requests + g.requests
                usage[group] = {**g.usage(), "cached": False}
                if error:
                    usage[group]["error"] = error
                replies.update(g.replies)
                nan = [n for n in names if math.isnan(got.get(n, math.nan))]
                failed += [(qid, n) for n in nan]
                if not nan:
                    with lock:
                        cache.put(key, got, details={"usage": g.usage(), "judge_replies": g.replies})
                with lock:
                    report.per_group_tokens[group] = report.per_group_tokens.get(group, 0) + g.tokens
                    report.prompt_tokens += g.prompt_tokens or 0
                    report.cached_tokens += g.cached_tokens or 0
            scores.update({n: (None if math.isnan(got.get(n, math.nan)) else got[n]) for n in names})
        with lock:
            report.failures += failed
            report.tokens += q_tokens
            report.requests += q_requests
            report.per_question_tokens[qid] = q_tokens
            report.scored.append(qid)
            rows[qid] = fix_row({"qid": qid, **scores, "usage": usage, "judge_replies": replies})
            if empty:
                rows[qid]["empty_answer"] = True
            _write_rows(run_dir, rows)

    with ThreadPoolExecutor(max_workers=max(1, len(evaluators))) as pool:
        for f in [pool.submit(score_question, row) for row in todo]:
            f.result()
    report.failures.sort()
    return report


def _probe(api_key: str) -> None:
    """One tiny request; print the rate-limit headers Groq sends for this key and model."""
    import asyncio

    from .groq import JUDGE_MODEL, REASONING_EFFORT, TEMPERATURE, key_fingerprint, make_client

    async def go():
        client = make_client(api_key)
        raw = await client.chat.completions.with_raw_response.create(
            model=JUDGE_MODEL, messages=[{"role": "user", "content": "Reply with OK"}],
            temperature=TEMPERATURE, reasoning_effort=REASONING_EFFORT)
        limits = {k: v for k, v in raw.headers.items() if k.lower().startswith("x-ratelimit")}
        print(f"key={key_fingerprint(api_key)} model={JUDGE_MODEL} reply={raw.parse().choices[0].message.content!r}")
        print(json.dumps(limits, indent=2))

    asyncio.run(go())


def main(argv: list[str]) -> int:
    from eval.acqpod.dataset import load_questions
    from eval.acqpod.exclusions import load_excluded

    from .groq import PAID_KEY_ENV, judge_id, key_fingerprint, load_paid_key, make_embeddings
    from .score import ragas_evaluate_fn, summarize

    key = load_paid_key()
    if key is None:
        print(f"no paid Groq key: add {PAID_KEY_ENV}=<your key> to .env in the repo root")
        return 2
    if argv == ["probe"]:
        _probe(key)
        return 0
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_dirs", type=Path, nargs="+")
    ap.add_argument("--metrics", choices=("retrieval", "all"), required=True)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--rpm", type=int, default=1000, help="the key's requests-per-minute limit")
    ap.add_argument("--tpm", type=int, default=250000, help="the key's tokens-per-minute limit")
    a = ap.parse_args(argv)
    fp = key_fingerprint(key)
    failed = False
    with ScorerLock():  # the cache below must not be shared with another running scorer
        ledger = LockedLedger(PAID_USAGE_PATH, Limits(rpm=a.rpm, tpm=a.tpm, rpd=10**9, tpd=10**12))
        embeddings, excluded, cache = make_embeddings(), load_excluded(), EvalCache()
        references = {q.qid: q.human_answer for q in load_questions()}
        evaluators = [ragas_evaluate_fn(key, ledger, fp, embeddings) for _ in range(a.workers)]
        for run_dir in a.run_dirs:
            started = datetime.now(timezone.utc)
            report = score_run_paid(run_dir, metrics=a.metrics, evaluators=evaluators, cache=cache,
                                    judge=judge_id(), excluded=excluded, references=references)
            seconds = (datetime.now(timezone.utc) - started).total_seconds()
            print(f"{run_dir}: scored {len(report.scored)} questions in {seconds:.0f}s; {report.tokens} tokens in "
                  f"{report.requests} requests; per group: "
                  + (", ".join(f"{g}={t}" for g, t in report.per_group_tokens.items()) or "none (all cached)")
                  + f"; failures: {report.failures or 'none'}")
            print(groq_cache_line(report))
            summary = summarize(run_dir, excluded)
            print(json.dumps(summary["metrics"], indent=2))
            failed = failed or any(f not in [(q, n) for q in summary["empty_answers"] for n in GENERATION]
                                   for f in report.failures)
        requests, tokens = ledger.used_today(fp, datetime.now(timezone.utc))
        prompt, cached = ledger.cached_today(fp, datetime.now(timezone.utc))
        print(f"paid key {fp} today (UTC): {requests} requests, {tokens} tokens; "
              f"Groq prompt cache {cached} of {prompt} input tokens")
    return 4 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
