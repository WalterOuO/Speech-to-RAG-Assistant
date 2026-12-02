"""Question answering over the indexed transcripts.

`retrieve` and `generate` are importable on their own so the evaluation can point them at another
collection or a fixed-sampling LLM. Nothing connects to Qdrant or builds the LLM at import time.
"""
from functools import partial
from typing import Callable

from fastapi import HTTPException
from langchain_core.documents import Document

from .prompt import build_prompt
from .rerank import get_scorer, rerank
from app.config import settings
from app.db.vector_store import fetch_chunks, get_llm, get_vector_store


def expand_windows(hits: list[Document], k: int, window: int,
                   fetch: Callable[[str, list[int]], dict[int, Document]]) -> list[Document]:
    """Each hit with `window` neighbouring chunks on each side, in rank order, until k windows.

    A hit whose window overlaps an accepted window of the same audio is skipped, so no text repeats.
    The window's text is the episode header once, then the chunks' bodies in order."""
    out, taken = [], {}
    for hit in hits:
        if len(out) == k:
            break
        src, cid = hit.metadata.get("source_audio"), hit.metadata["chunk_id"]
        lo, hi = max(0, cid - window), cid + window
        if any(lo <= b and a <= hi for a, b in taken.get(src, [])):
            continue
        chunks = fetch(src, list(range(lo, hi + 1)))
        ids = sorted(chunks)
        lo, hi = ids[0], ids[-1]
        header = hit.metadata.get("header", "")
        text = header + "".join(chunks[i].metadata.get("body", chunks[i].page_content) for i in ids)
        out.append(Document(page_content=text, metadata={**hit.metadata, "window": [lo, hi]}))
        taken.setdefault(src, []).append((lo, hi))
    return out


def retrieve(question: str, k: int | None = None, collection_name: str | None = None) -> list[Document]:
    """Top-k chunks by Qdrant hybrid search (dense + BM25 sparse, fused server-side with RRF).

    With RERANK_MODEL or RAG_WINDOW, RAG_CANDIDATES hits are fetched, reranked by the cross-encoder
    (if set), then returned as neighbour windows (if set) or cut to k."""
    k = k or settings.RAG_TOP_K
    windowed = settings.RAG_WINDOW > 0
    if windowed and (settings.CHUNK_STRATEGY != "sentences" or settings.CHUNK_OVERLAP_SENTENCES):
        # windows are stitched from chunk bodies, which only join back into the text when chunks are
        # sentence-aligned and do not overlap; anything else would repeat or glue text together
        raise ValueError("RAG_WINDOW needs CHUNK_STRATEGY='sentences' and CHUNK_OVERLAP_SENTENCES=0")
    wide = windowed or bool(settings.RERANK_MODEL)
    hits = get_vector_store(collection_name).similarity_search(
        question, k=settings.RAG_CANDIDATES if wide else k)
    if settings.RERANK_MODEL:
        hits = rerank(question, hits, get_scorer(settings.RERANK_MODEL))
    if windowed:
        return expand_windows(hits, k=k, window=settings.RAG_WINDOW,
                              fetch=partial(fetch_chunks, collection_name))
    return hits[:k] if wide else hits


def build_context(docs: list[Document]) -> str:
    return "".join(f"\n[Chunk {d.metadata.get('chunk_id')}]\n{d.page_content}\n" for d in docs)


def generate(question: str, docs: list[Document], llm=None) -> str:
    return str((llm or get_llm()).invoke(build_prompt(build_context(docs), question)))


def ask_question(question):
    relevant_docs = retrieve(question)

    if not relevant_docs:
        return {"question": question,
                "answer": "No relevant reference material was found in the documents.",
                "sources": []
                }

    sources = [{"filename": d.metadata.get("source_audio") or d.metadata.get("source"),
                "chunk": d.metadata.get("chunk_id"),
                **({"window": d.metadata["window"]} if "window" in d.metadata else {}),
                "text": d.page_content} for d in relevant_docs]

    try:
        answer = generate(question, relevant_docs)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ollama call failed: {str(e)}")
    return {"question": question, "answer": answer, "sources": sources}
