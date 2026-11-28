"""Question answering over the indexed transcripts.

`retrieve` and `generate` are importable on their own so the evaluation can point them at another
collection or a fixed-sampling LLM. Nothing connects to Qdrant or builds the LLM at import time.
"""
from fastapi import HTTPException
from langchain_core.documents import Document

from .prompt import build_prompt
from app.config import settings
from app.db.vector_store import get_vector_store, get_llm


def retrieve(question: str, k: int | None = None, collection_name: str | None = None) -> list[Document]:
    """Top-k chunks by Qdrant hybrid search (dense + BM25 sparse, fused server-side with RRF)."""
    return get_vector_store(collection_name).similarity_search(question, k=k or settings.RAG_TOP_K)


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
                "chunk": d.metadata.get("chunk_id")} for d in relevant_docs]

    try:
        answer = generate(question, relevant_docs)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ollama call failed: {str(e)}")
    return {"question": question, "answer": answer, "sources": sources}
