"""Score a RAG run with RAGAS on the Groq judge, in budget-checked batches (spec 5.4).

    python -m eval.acqpod.judge.score <run_dir> --metrics retrieval|all [--limit N] [--batch-size N]

Reads <run_dir>/answers.jsonl, writes ragas.jsonl (per question: scores, the judge's replies, tokens per
cache group), ragas_meta.json, and on completion ragas.json / ragas.md. Each question's scores are cached
under three keys (see cache.py), so a rerun after an interruption or the next day picks up where it
stopped.

Keys come from GROQ_API_KEY_1, _2, ... (and a bare GROQ_API_KEY). Before each batch the first key whose
remaining daily budget covers the batch is used; a key Groq rate-limits is dropped for the rest of the
run and the question is retried on the next key. Exit codes: 2 = no key, 3 = every key is out of budget.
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

from .budget import TOKEN_BREAKDOWN, UsageLedger
from .cache import EvalCache, JudgeId, correctness_key, faithfulness_key, retrieval_key
from .refusal_fix import fix_row

RETRIEVAL = ("context_precision", "context_recall")
GENERATION = ("faithfulness", "answer_correctness")
ALL_METRICS = RETRIEVAL + GENERATION

# (sample, metric names) -> (scores, total tokens, requests, judge replies per metric[, token breakdown])
# The optional fifth item maps budget.TOKEN_BREAKDOWN (input, output, Groq-prompt-cached tokens) to counts.
EvaluateFn = Callable[[dict, tuple[str, ...]], tuple]


class GroupUsage:
    """Accumulates one cache group's judge calls (a NaN is retried once, so a group can take two)."""

    def __init__(self):
        self.tokens, self.requests, self.replies = 0, 0, {}
        self.breakdown: dict[str, int] | None = None  # None: the evaluator reported no breakdown

    def add(self, result) -> dict[str, float]:
        got, tokens, requests, replies, *extra = result
        self.tokens, self.requests, self.replies = self.tokens + tokens, self.requests + requests, replies
        if extra:
            self.breakdown = self.breakdown or dict.fromkeys(TOKEN_BREAKDOWN, 0)
            for name in TOKEN_BREAKDOWN:
                self.breakdown[name] += extra[0].get(name, 0)
        return got

    def usage(self) -> dict:
        return {"tokens": self.tokens, "requests": self.requests, **(self.breakdown or {})}

    def add_to(self, report: "ScoreReport") -> None:
        for name, n in (self.breakdown or {}).items():
            setattr(report, name, getattr(report, name) + n)


@dataclass
class ScoreReport:
    scored: list[str] = field(default_factory=list)
    failures: list[tuple[str, str]] = field(default_factory=list)
    stopped_for_budget: bool = False
    tokens: int = 0
    requests: int = 0
    prompt_tokens: int = 0  # spent this run: input, output, and input served from Groq's prompt cache
    completion_tokens: int = 0
    cached_tokens: int = 0
    per_question_tokens: dict[str, int] = field(default_factory=dict)
    per_group_tokens: dict[str, int] = field(default_factory=dict)  # spent this run, per cache group
    keys_used: list[str] = field(default_factory=list)  # fingerprints, in the order they were used
    exhausted_keys: list[str] = field(default_factory=list)  # rate-limited by Groq during this run


class _OutOfKeys(Exception):
    pass


LOCK_PATH = Path("eval/results/score.lock")


class ScorerLock:
    """One scorer at a time: the cache and the usage ledger are read once and rewritten whole, so two
    concurrent scorers would overwrite each other's entries and under-count the day's usage."""

    def __init__(self, path: Path = LOCK_PATH):
        self.path = Path(path)

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise RuntimeError(f"another scorer is running ({self.path} exists); "
                               "if none is, delete that file and rerun") from None
        os.write(fd, datetime.now(timezone.utc).isoformat().encode())
        os.close(fd)
        return self

    def __exit__(self, *exc):
        self.path.unlink(missing_ok=True)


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


def score_run(run_dir: Path, *, metrics: str, cache: EvalCache, ledger: UsageLedger, judge: JudgeId,
              excluded: frozenset[str], references: dict[str, str],
              evaluate_fn: EvaluateFn | None = None, fp: str | None = None,
              evaluators: list[tuple[str, EvaluateFn]] | None = None, exhausted_errors: tuple = (),
              batch_size: int = 5, est_tokens_per_question: int = 15000, est_requests_per_question: int = 10,
              limit: int | None = None, now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
              embedding_model: str | None = None) -> ScoreReport:
    """Score the run's questions. `evaluators` is [(key fingerprint, evaluate_fn)] in preference order;
    a single key can be given as `fp` and `evaluate_fn` instead."""
    if metrics not in ("retrieval", "all"):
        raise ValueError(f"metrics must be 'retrieval' or 'all', not {metrics!r}")
    run_dir = Path(run_dir)
    keys = list(evaluators) if evaluators is not None else [(fp, evaluate_fn)]
    embedding = embedding_model or _embedding_model()
    todo = [r for r in load_answers(run_dir) if r["qid"] not in excluded][:limit]
    (run_dir / "ragas_meta.json").write_text(json.dumps({
        "judge": asdict(judge), "embedding_model": embedding, "answer_correctness_weights": [0.75, 0.25],
        "metric_set": metrics, "scored_at": now().isoformat()}, indent=2) + "\n", encoding="utf-8")

    report, rows = ScoreReport(), {}
    measured = {"tokens": 0, "requests": 0, "n": 0}  # questions that actually called the judge this run
    current = None  # the (fingerprint, evaluate_fn) in use

    def pick(n_questions: int):
        """The first key not rate-limited this run whose remaining daily budget covers n questions."""
        n = measured["n"]
        per_tok = measured["tokens"] / n if n else est_tokens_per_question
        per_req = measured["requests"] / n if n else est_requests_per_question
        for k_fp, k_fn in keys:
            if k_fp not in report.exhausted_keys and ledger.can_start_batch(
                    k_fp, math.ceil(per_req * n_questions), math.ceil(per_tok * n_questions), now()):
                return k_fp, k_fn
        return None

    def call(sample, names, questions_left: int):
        nonlocal current
        while True:
            if current[0] not in report.keys_used:
                report.keys_used.append(current[0])
            try:
                return current[1](sample, names)
            except exhausted_errors:  # Groq says this key is out of quota: drop it, retry on the next
                report.exhausted_keys.append(current[0])
                current = pick(questions_left)
                if current is None:
                    raise _OutOfKeys

    def score_question(row, questions_left: int) -> None:
        qid = row["qid"]
        sample, groups = _groups(row, references[qid], metrics, judge, embedding)
        scores, usage, replies, q_tokens, q_requests = {}, {}, {}, 0, 0
        empty = metrics == "all" and not (row.get("answer") or "").strip()
        if empty:  # a generation failure, not a judging one: never sent, never retried, reported apart
            groups = [g for g in groups if g[0] == "retrieval"]
            scores.update({n: None for n in GENERATION})
            report.failures += [(qid, n) for n in GENERATION]
        for group, names, key in groups:
            entry = cache.get_entry(key)
            if entry is not None:
                got, details = entry["scores"], entry["details"]
                usage[group] = {**details.get("usage", {"tokens": None, "requests": None}), "cached": True}
                replies.update(details.get("judge_replies", {}))
            else:
                got, g = {}, GroupUsage()
                for _attempt in range(2):  # a NaN gets one retry
                    got = g.add(call(sample, names, questions_left))
                    if not any(math.isnan(v) for v in got.values()):
                        break
                q_tokens, q_requests = q_tokens + g.tokens, q_requests + g.requests
                report.per_group_tokens[group] = report.per_group_tokens.get(group, 0) + g.tokens
                g.add_to(report)
                usage[group] = {**g.usage(), "cached": False}
                replies.update(g.replies)
                nan = [n for n in names if math.isnan(got.get(n, math.nan))]
                report.failures += [(qid, n) for n in nan]
                if not nan:
                    cache.put(key, got, details={"usage": g.usage(), "judge_replies": g.replies})
            scores.update({n: (None if math.isnan(got.get(n, math.nan)) else got[n]) for n in names})
        if q_requests:
            measured["tokens"] += q_tokens
            measured["requests"] += q_requests
            measured["n"] += 1
        report.tokens += q_tokens
        report.requests += q_requests
        report.per_question_tokens[qid] = q_tokens
        report.scored.append(qid)
        rows[qid] = fix_row({"qid": qid, **scores, "usage": usage, "judge_replies": replies})
        if empty:
            rows[qid]["empty_answer"] = True
        _write_rows(run_dir, rows)

    for start in range(0, len(todo), batch_size):
        batch = todo[start:start + batch_size]
        current = pick(len(batch))
        if current is None:
            report.stopped_for_budget = True
            break
        try:
            for i, row in enumerate(batch):
                score_question(row, len(batch) - i)
        except _OutOfKeys:
            report.stopped_for_budget = True
            break
    return report


def summarize(run_dir: Path, excluded: frozenset[str]) -> dict:
    run_dir = Path(run_dir)
    rows = [json.loads(l) for l in (run_dir / "ragas.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    meta_path = run_dir / "ragas_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    summary = {"metrics": {}, "failures": [], "excluded": sorted(excluded), "n_rows": len(rows),
               "empty_answers": [r["qid"] for r in rows if r.get("empty_answer")],
               "answer_correctness_fixed": sorted(r["qid"] for r in rows if r.get("answer_correctness_fix")), **meta}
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
              f"Empty generated answers, not judged ({len(summary['empty_answers'])}): "
              + (", ".join(summary["empty_answers"]) or "none"),
              f"Failed scores ({len(summary['failures'])}): "
              + (", ".join(f"{q} {m}" for q, m in summary["failures"]) or "none"), ""]
    (run_dir / "ragas.md").write_text("\n".join(lines), encoding="utf-8")
    return summary


def token_summary_line(report: ScoreReport) -> str:
    rate = f"{report.cached_tokens / report.prompt_tokens:.1%}" if report.prompt_tokens else "-"
    return (f"tokens this run: total {report.tokens} = input {report.prompt_tokens} + output "
            f"{report.completion_tokens}; Groq prompt cache served {report.cached_tokens} input tokens ({rate})")


def _api_error(e: BaseException):
    """The openai/httpx error behind `e`, if any: instructor and tenacity wrap the original exception."""
    import httpx
    import openai

    seen, todo = set(), [e]
    while todo:
        x = todo.pop(0)
        if x is None or id(x) in seen:
            continue
        seen.add(id(x))
        if isinstance(x, (openai.APIError, httpx.HTTPError)):
            return x
        todo += [x.__cause__, x.__context__, *[a for a in getattr(x, "args", ()) if isinstance(a, BaseException)]]
        for attempt in getattr(x, "failed_attempts", None) or []:  # instructor's InstructorRetryException
            todo.append(getattr(attempt, "exception", None))
        last = getattr(x, "last_attempt", None)  # tenacity's RetryError
        if last is not None and hasattr(last, "exception"):
            todo.append(last.exception())
    return None


def ragas_evaluate_fn(api_key: str, ledger: UsageLedger, fp: str, embeddings=None, transport=None,
                      max_retries: int = 6) -> EvaluateFn:
    """The real judge for one key: the four metrics on one Groq client, awaited one at a time."""
    from .budget import GroqMeter
    from .groq import make_client, make_embeddings, make_judge, make_metrics

    loop = asyncio.new_event_loop()
    meter = GroqMeter(ledger, fp, clock=lambda: datetime.now(timezone.utc))
    client = make_client(api_key, event_hooks=meter.hooks(), transport=transport, max_retries=max_retries)
    metrics = make_metrics(make_judge(client), embeddings or make_embeddings())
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
            except Exception as e:
                api = _api_error(e)
                if api is not None:  # quota, network or server trouble: the caller rotates keys or stops
                    raise api from e
                # the judge's reply could not be parsed into a score
                print(f"  {name}: unscorable reply ({type(e).__name__}: {e})", file=sys.stderr)
                out[name] = math.nan
            replies[name] = meter.replies[start:]  # the judge's verdicts and reasons behind this score
        return out, replies

    def evaluate(sample, names):
        tokens, requests = meter.tokens, meter.requests
        before = {name: getattr(meter, name) for name in TOKEN_BREAKDOWN}
        out, replies = loop.run_until_complete(one(sample, names))
        return (out, meter.tokens - tokens, meter.requests - requests, replies,
                {name: getattr(meter, name) - n for name, n in before.items()})

    return evaluate


def main(argv: list[str]) -> int:
    import openai

    from eval.acqpod.dataset import load_questions
    from eval.acqpod.exclusions import load_excluded

    from .groq import judge_id, key_fingerprint, load_api_keys, make_embeddings

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("--metrics", choices=("retrieval", "all"), required=True)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--batch-size", type=int, default=5)
    a = ap.parse_args(argv)
    api_keys = load_api_keys()
    if not api_keys:
        print("no Groq key: add GROQ_API_KEY_1=<your key> (and _2, _3, ...) to .env in the repo root")
        return 2
    with ScorerLock():  # the cache and ledger below must not be shared with another running scorer
        ledger, excluded, embeddings = UsageLedger(), load_excluded(), make_embeddings()
        evaluators = [(key_fingerprint(k), ragas_evaluate_fn(k, ledger, key_fingerprint(k), embeddings))
                      for k in api_keys]
        report = score_run(a.run_dir, metrics=a.metrics, evaluators=evaluators,
                           exhausted_errors=(openai.RateLimitError,), cache=EvalCache(), ledger=ledger,
                           judge=judge_id(), excluded=excluded,
                           references={q.qid: q.human_answer for q in load_questions()},
                           batch_size=a.batch_size, limit=a.limit)
    per_q = ", ".join(f"{q}={t}" for q, t in report.per_question_tokens.items())
    print(f"scored {len(report.scored)} questions; this run used {report.tokens} tokens in "
          f"{report.requests} requests ({per_q}); failures: {report.failures or 'none'}")
    print("tokens spent this run per group: "
          + (", ".join(f"{g}={t}" for g, t in report.per_group_tokens.items()) or "none (all cached)"))
    print(token_summary_line(report))
    today = datetime.now(timezone.utc)
    for i, (k_fp, _) in enumerate(evaluators, start=1):
        requests, tokens = ledger.used_today(k_fp, today)
        flag = " (rate-limited by Groq this run)" if k_fp in report.exhausted_keys else ""
        print(f"key #{i} {k_fp} today (UTC): {requests}/{ledger.limits.rpd} requests, "
              f"{tokens}/{ledger.limits.tpd} tokens{flag}")
    if report.stopped_for_budget:
        print("stopped: no key has enough of today's budget left for the next batch. "
              "Add keys to .env or wait for the daily reset (UTC midnight), then rerun the same command.")
        return 3
    summary = summarize(a.run_dir, excluded)
    print(json.dumps(summary["metrics"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
