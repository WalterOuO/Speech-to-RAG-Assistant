"""Time the cross-encoder reranker on CPU: 80 questions, RAG_CANDIDATES candidates each (spec step 4, ④).

.\\eval\\docker_eval.ps1 eval.acqpod.retrieval.latency --collection acqpod_r4_v1 --model BAAI/bge-reranker-base

Writes eval/results/04-retrieval/latency_<model short name>.json with {"model", "mean_s", "p90_s", "n"}.
Only the reranking is timed (not the search); the first call, which loads the model, is not counted.
The plan adopts the first candidate model whose mean is at most MAX_MEAN_S seconds.
"""
import argparse
import json
import statistics
import time
from pathlib import Path

OUT_DIR = Path("eval/results/04-retrieval")
MAX_MEAN_S = 2.0


def time_reranks(questions: list[str], candidates_for, rerank_fn, clock=time.perf_counter) -> list[float]:
    """Seconds per question spent in rerank_fn(question, candidates)."""
    out = []
    for q in questions:
        docs = candidates_for(q)
        start = clock()
        rerank_fn(q, docs)
        out.append(clock() - start)
    return out


def summary(model: str, seconds: list[float]) -> dict:
    ordered = sorted(seconds)
    return {"model": model, "mean_s": statistics.mean(seconds),
            "p90_s": ordered[min(len(ordered) - 1, int(0.9 * len(ordered)))], "n": len(seconds),
            "max_mean_s": MAX_MEAN_S}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--collection", required=True)
    ap.add_argument("--model", required=True)
    a = ap.parse_args()

    from app.config import settings
    from app.db.vector_store import get_vector_store
    from app.services.rerank import get_scorer, rerank
    from eval.acqpod.dataset import load_questions

    store = get_vector_store(a.collection)
    score = get_scorer(a.model)
    score([("warm up", "load the model")])
    seconds = time_reranks([q.question for q in load_questions()],
                           lambda q: store.similarity_search(q, k=settings.RAG_CANDIDATES),
                           lambda q, docs: rerank(q, docs, score))
    result = summary(a.model, seconds)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"latency_{a.model.split('/')[-1]}.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result), "->", out)


if __name__ == "__main__":
    main()
