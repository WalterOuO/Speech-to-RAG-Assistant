"""Index a folder of transcripts (one <episode>.txt per evaluated episode) into a Qdrant collection.

.\\eval\\docker_eval.ps1 eval.acqpod.build_index --transcripts DIR --collection NAME [--recreate]

Uses the product's chunking and indexing (`index_transcript`), so the eval index is built exactly like
an upload. Writes eval/results/01-setup/index_<NAME>.json. Collections are named acqpod_<variant>.
"""
import argparse
import json
from pathlib import Path

from qdrant_client import QdrantClient

from eval.acqpod.dataset import EPISODES

RESULTS = Path("eval/results/01-setup")


def load_transcripts(folder: Path, episodes=EPISODES) -> dict[str, str]:
    missing = [ep for ep in episodes if not (folder / f"{ep}.txt").exists()]
    if missing:
        raise FileNotFoundError(f"{folder} is missing {len(missing)} transcripts: {', '.join(missing)}")
    return {ep: (folder / f"{ep}.txt").read_text(encoding="utf-8") for ep in episodes}


def prepare_collection(client: QdrantClient, name: str, recreate: bool) -> None:
    """Refuse to add to a collection that already has points, unless asked to delete it first."""
    if not client.collection_exists(name):
        return
    if recreate:
        client.delete_collection(name)
        return
    n = client.count(name, exact=True).count
    if n:
        raise ValueError(f"collection {name!r} already has {n} points; pass --recreate")


def index_episodes(transcripts: dict[str, str], collection: str, index_fn,
                   summaries: dict[str, str] | None = None) -> dict[str, int]:
    """Chunk count per episode; each episode is indexed as the upload <episode>.mp3, with its summary."""
    chunks = {}
    for ep, text in transcripts.items():
        chunks[ep] = index_fn(text, f"{ep}.mp3", collection, summary=(summaries or {}).get(ep))
        print(ep, chunks[ep], flush=True)
    return chunks


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--transcripts", type=Path, required=True)
    ap.add_argument("--collection", required=True)
    ap.add_argument("--recreate", action="store_true")
    ap.add_argument("--variant", help="a step 4 retrieval variant (eval/acqpod/retrieval/variants.py)")
    ap.add_argument("--summaries", type=Path,
                    help="use these cached summaries as they are (no LLM, nothing written), e.g. V4's for "
                         "another transcript, so only the chunk text differs")
    args = ap.parse_args()

    from app.config import settings
    from app.db.vector_store import get_client, get_llm
    from app.tasks.speech_tasks import index_transcript
    from eval.acqpod.retrieval.variants import (SUMMARIES_PATH, apply_variant, load_fixed_summaries,
                                                load_or_make_summaries)

    applied = apply_variant(args.variant, settings)  # no --variant = baseline, not the product defaults
    transcripts = load_transcripts(args.transcripts)
    prepare_collection(get_client(), args.collection, args.recreate)
    summaries = None
    if settings.EPISODE_HEADER and settings.EPISODE_SUMMARY and args.summaries:
        summaries = load_fixed_summaries(args.summaries, list(transcripts))
    elif settings.EPISODE_HEADER and settings.EPISODE_SUMMARY:  # fixed sampling, cached for V3 and V4
        llm = get_llm(temperature=0.0, seed=42)
        summaries = load_or_make_summaries(transcripts, SUMMARIES_PATH, lambda p: str(llm.invoke(p)))
    chunks = index_episodes(transcripts, args.collection, index_transcript, summaries)
    summary = {"collection": args.collection, "transcripts": str(args.transcripts), "episodes": chunks,
               "total": sum(chunks.values()), "CHUNK_SIZE": settings.CHUNK_SIZE,
               "CHUNK_OVERLAP": settings.CHUNK_OVERLAP, "EMBEDDING_MODEL": settings.EMBEDDING_MODEL,
               "variant": args.variant, "settings": applied,
               "summaries": str(args.summaries) if args.summaries else None}
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"index_{args.collection}.json"
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"{summary['total']} chunks -> {args.collection}; {out}")


if __name__ == "__main__":
    main()
