"""The step 4 retrieval variants (spec step 4) as settings overrides, and the cached episode summaries.

V1 = sentence chunks (①) + episode header (②) + neighbour window (⑤); V2 adds the reranker (④), V3 the
episode summary (③), V4 both. build_index and rag.run apply the same overrides with --variant, so a
variant is indexed and queried exactly as the product would run with those settings.
"""
import hashlib
import json
from pathlib import Path
from typing import Callable

SUMMARIES_PATH = Path("eval/results/04-retrieval/summaries.json")

# The product defaults before step 4. Every variant starts from these and sets every retrieval setting,
# so the product defaults (retrieval_opt = V4 since Task 8) never leak into an evaluation run.
BASELINE = {"CHUNK_STRATEGY": "chars", "CHUNK_SIZE": 1000, "CHUNK_OVERLAP": 20, "CHUNK_OVERLAP_SENTENCES": 0,
            "EPISODE_HEADER": False, "EPISODE_SUMMARY": False, "RAG_WINDOW": 0, "RAG_CANDIDATES": 20,
            "RERANK_MODEL": "", "RAG_TOP_K": 5}
_V1 = BASELINE | {"CHUNK_STRATEGY": "sentences", "CHUNK_SIZE": 400, "EPISODE_HEADER": True, "RAG_WINDOW": 1}
# the reranker that passed the latency check in Task 7 (decisions D1)
_RERANK = {"RERANK_MODEL": "BAAI/bge-reranker-base"}
_SUMMARY = {"EPISODE_SUMMARY": True}

VARIANTS: dict[str, dict] = {
    "baseline": BASELINE,
    "v1": _V1,
    "v2": _V1 | _RERANK,
    "v3": _V1 | _SUMMARY,
    "v4": _V1 | _RERANK | _SUMMARY,
}


def apply_variant(name: str | None, settings) -> dict:
    """Write the variant's overrides onto `settings` (no variant = baseline); returns them, to be
    recorded with the results."""
    overrides = VARIANTS[name or "baseline"]
    for key, value in overrides.items():
        setattr(settings, key, value)
    return dict(overrides)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_or_make_summaries(transcripts: dict[str, str], path: Path, llm: Callable[[str], str]) -> dict[str, str]:
    """One summary per episode, cached in `path` with the transcript's hash: an episode whose transcript
    is unchanged is never summarized again, and each new summary is written as soon as it exists."""
    from app.services.summary import summarize_episode

    path = Path(path)
    cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    out = {}
    for ep, text in transcripts.items():
        entry = cache.get(ep)
        if entry is None or entry["sha256"] != _sha(text):
            cache[ep] = {"sha256": _sha(text), "summary": summarize_episode(text, llm)}
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(cache, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        out[ep] = cache[ep]["summary"]
    return out


def load_fixed_summaries(path: Path, episodes) -> dict[str, str]:
    """The cached summaries in `path` as they are, whatever transcript they came from; nothing is
    written. For indexing another transcript with the same summaries, so only the chunk text differs."""
    cache = json.loads(Path(path).read_text(encoding="utf-8"))
    missing = [ep for ep in episodes if ep not in cache]
    if missing:
        raise KeyError(f"{path} has no summary for: {', '.join(missing)}")
    return {ep: cache[ep]["summary"] for ep in episodes}
