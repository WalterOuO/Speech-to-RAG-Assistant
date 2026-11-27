from fastapi import HTTPException

from .prompt import build_prompt
from app.config import settings
from app.db.vector_store import get_vector_store, get_llm

vector_store = get_vector_store()
llm = get_llm()


def build_hybrid_retriever():
    """Qdrant hybrid retriever: dense + BM25 sparse search fused server-side (RRF)."""
    return vector_store.as_retriever(search_kwargs={"k": settings.RAG_TOP_K})


def ask_question(question):
    hybrid_retriever = build_hybrid_retriever()
    relevant_docs = hybrid_retriever.invoke(question)

    if not relevant_docs:
        return {"question": question,
                "answer": "No relevant reference material was found in the documents.",
                "sources": []
                }

    # add source information to the response
    context = ""
    sources = []
    for doc in relevant_docs:
        chunk_id = doc.metadata.get("chunk_id")
        context += f"\n[Chunk {chunk_id}]\n{doc.page_content}\n"

        sources.append({
            "filename": doc.metadata.get("source_audio") or
                        doc.metadata.get("source"),
            "chunk": chunk_id
        })

    prompt = build_prompt(context, question)

    # Generate Answer using LLM
    try:
        answer = str(llm.invoke(prompt))
        return {
            "question": question,
            "answer": answer,
            "sources": sources
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ollama call failed: {str(e)}")
