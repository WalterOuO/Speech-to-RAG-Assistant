"""Cross-encoder reranking of retrieved candidates, on CPU so it never competes with the LLM for the GPU.

The model is loaded on first use (one per model name) and scores (question, chunk text) pairs.
"""
from functools import lru_cache
from typing import Callable

from langchain_core.documents import Document

Scorer = Callable[[list[tuple[str, str]]], list[float]]


@lru_cache(maxsize=None)
def get_scorer(model: str) -> Scorer:
    from sentence_transformers import CrossEncoder

    encoder = CrossEncoder(model, device="cpu")
    return lambda pairs: [float(s) for s in encoder.predict(pairs)] if pairs else []


def rerank(question: str, docs: list[Document], score: Scorer) -> list[Document]:
    """`docs` by descending score; equal scores keep their original order."""
    scores = score([(question, d.page_content) for d in docs])
    order = sorted(range(len(docs)), key=lambda i: -scores[i])
    return [docs[i] for i in order]
