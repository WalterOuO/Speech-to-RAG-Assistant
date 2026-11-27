from fastapi import HTTPException
from langchain_core.documents import Document
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever

from .prompt import build_prompt
from app.db.chroma_client import get_vector_store, get_llm

TOP_K = 5

vector_store = get_vector_store()
llm = get_llm()


def build_hybrid_retriever():
    """
    Build Hybrid Retriever:
    1. Dense Vector Search
    2. BM25 Keyword Search
    """

    # 1. Dense Vector Retriever
    vector_retriever = vector_store.as_retriever(
        search_type="similarity",
        search_kwargs={"k": TOP_K}
    )

    # get all documents and their metadata from the vector store
    data = vector_store.get(include=["documents", "metadatas"])

    raw_docs = data.get("documents") or []
    raw_metas = data.get("metadatas") or []

    if not raw_docs:
        return vector_retriever

    documents = [
        Document(page_content=content, metadata=metadata or {})
        for content, metadata in zip(raw_docs, raw_metas)
    ]

    # 2. BM25 Retriever
    bm25_retriever = BM25Retriever.from_documents(documents)
    bm25_retriever.k = TOP_K

    # Hybrid Search
    return EnsembleRetriever(
        retrievers=[bm25_retriever, vector_retriever],
        weights=[0.5, 0.5]
    )


def ask_question(question):
    hybrid_retriever = build_hybrid_retriever()
    relevant_docs = hybrid_retriever.invoke(question)[:TOP_K]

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
