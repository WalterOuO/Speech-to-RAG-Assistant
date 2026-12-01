"""Run the 80 questions through the product's retrieve/generate on one collection.

    .\\eval\\docker_eval.ps1 eval.acqpod.rag.run --collection acqpod_baseline --out eval/results/<stage>/<run> [--no-generate]

Writes answers.jsonl (per question: ranked contexts and the answer, null with --no-generate) and run.json
(the settings). Answers use fixed sampling (temperature 0, seed 42) so two runs differ only in what was
changed. All questions are run; the frozen exclusions are applied when scoring.
"""
import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

TEMPERATURE = 0.0
SEED = 42


def require_collection(client, name: str) -> int:
    """Number of points in `name`. Checked on the raw client: get_vector_store would create it empty."""
    if not client.collection_exists(name):
        raise ValueError(f"collection {name!r} does not exist; build it with eval.acqpod.build_index")
    n = client.count(name, exact=True).count
    if not n:
        raise ValueError(f"collection {name!r} is empty")
    return n


def run_questions(questions, retrieve_fn, generate_fn, k: int) -> list[dict]:
    """Per question: the top-k chunks in rank order and the answer (None when generate_fn is None)."""
    rows = []
    for q in questions:
        docs = list(retrieve_fn(q.question))[:k]
        contexts = [{"rank": rank,
                     "source": Path(d.metadata.get("source_audio") or d.metadata.get("source") or "").stem,
                     "chunk_id": d.metadata.get("chunk_id"),
                     "text": d.page_content}
                    for rank, d in enumerate(docs, start=1)]
        answer = generate_fn(q.question, docs) if generate_fn else None
        rows.append({"qid": q.qid, "question": q.question, "contexts": contexts, "answer": answer})
        print(q.qid, len(contexts), "contexts", "" if answer is None else f"{len(answer)} chars", flush=True)
    return rows


def _git_head() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--collection", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--no-generate", action="store_true")
    ap.add_argument("--variant", help="a step 4 retrieval variant (eval/acqpod/retrieval/variants.py)")
    a = ap.parse_args()

    from app.config import settings
    from app.db.vector_store import get_client, get_llm
    from app.services.rag_service import generate, retrieve
    from eval.acqpod.dataset import load_questions
    from eval.acqpod.retrieval.variants import apply_variant

    applied = apply_variant(a.variant, settings)  # no --variant = baseline, not the product defaults

    points = require_collection(get_client(), a.collection)
    k = settings.RAG_TOP_K
    llm = None if a.no_generate else get_llm(temperature=TEMPERATURE, seed=SEED)
    rows = run_questions(load_questions(), lambda q: retrieve(q, k=k, collection_name=a.collection),
                         None if a.no_generate else (lambda q, docs: generate(q, docs, llm=llm)), k=k)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "answers.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                         encoding="utf-8")
    run = {"collection": a.collection, "points": points, "k": k, "embedding_model": settings.EMBEDDING_MODEL,
           "llm": None if a.no_generate else settings.OLLAMA_MODEL,
           "sampling": None if a.no_generate else {"temperature": TEMPERATURE, "seed": SEED},
           "num_ctx": settings.OLLAMA_NUM_CTX, "chunk_size": settings.CHUNK_SIZE,
           "chunk_overlap": settings.CHUNK_OVERLAP, "variant": a.variant, "settings": applied,
           "questions": len(rows),
           "started_utc": datetime.now(timezone.utc).isoformat(), "git_head": _git_head()}
    (a.out / "run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    print(f"{len(rows)} questions -> {a.out}")


if __name__ == "__main__":
    main()
