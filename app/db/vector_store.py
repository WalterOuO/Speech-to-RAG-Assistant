"""Qdrant-backed vector store (dense + BM25 sparse hybrid) and the LLM client.

Heavy objects (Qdrant connection, embedding models, LLM) are created lazily on the
first getter call, so importing this module stays cheap.
"""
from functools import lru_cache

from qdrant_client import QdrantClient, models

from app.config import settings

DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "sparse"
SPARSE_MODEL_NAME = "Qdrant/bm25"


def ensure_collection(client: QdrantClient, collection_name: str, dense_dim: int) -> None:
    """Create the hybrid collection if it does not exist yet.

    The sparse vector uses the IDF modifier, which Qdrant needs to turn the BM25
    term frequencies produced by FastEmbed into proper BM25 scores.
    """
    if client.collection_exists(collection_name):
        return
    try:
        client.create_collection(
            collection_name=collection_name,
            vectors_config={
                DENSE_VECTOR_NAME: models.VectorParams(size=dense_dim, distance=models.Distance.COSINE),
            },
            sparse_vectors_config={
                SPARSE_VECTOR_NAME: models.SparseVectorParams(modifier=models.Modifier.IDF),
            },
        )
    except Exception:
        # web and worker start concurrently; if the other process won the race
        # (Qdrant answers 409 Conflict), the collection now exists and that's fine.
        if not client.collection_exists(collection_name):
            raise


def build_vector_store(client, collection_name, embeddings, sparse_embeddings):
    from langchain_qdrant import QdrantVectorStore, RetrievalMode

    return QdrantVectorStore(
        client=client,
        collection_name=collection_name,
        embedding=embeddings,
        sparse_embedding=sparse_embeddings,
        retrieval_mode=RetrievalMode.HYBRID,
        vector_name=DENSE_VECTOR_NAME,
        sparse_vector_name=SPARSE_VECTOR_NAME,
    )


@lru_cache(maxsize=1)
def get_client() -> QdrantClient:
    return QdrantClient(url=settings.QDRANT_URL)


@lru_cache(maxsize=1)
def get_embeddings():
    from langchain_huggingface import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(model_name=settings.EMBEDDING_MODEL)


@lru_cache(maxsize=1)
def get_sparse_embeddings():
    from langchain_qdrant import FastEmbedSparse

    return FastEmbedSparse(model_name=SPARSE_MODEL_NAME)


@lru_cache(maxsize=None)
def get_vector_store(collection_name: str | None = None):
    """The hybrid store for `collection_name` (None = settings.QDRANT_COLLECTION), one per name."""
    name = collection_name or settings.QDRANT_COLLECTION
    embeddings = get_embeddings()
    client = get_client()
    dense_dim = len(embeddings.embed_query("dimension probe"))
    ensure_collection(client, name, dense_dim)
    return build_vector_store(client, name, embeddings, get_sparse_embeddings())


@lru_cache(maxsize=None)
def get_llm(temperature: float | None = None, seed: int | None = None):
    """The Ollama LLM; temperature/seed are passed only when given, so the product default is unchanged."""
    from langchain_ollama import OllamaLLM

    sampling = {k: v for k, v in (("temperature", temperature), ("seed", seed)) if v is not None}
    return OllamaLLM(
        model=settings.OLLAMA_MODEL,
        base_url=settings.OLLAMA_HOST,
        num_ctx=settings.OLLAMA_NUM_CTX,
        reasoning=settings.OLLAMA_REASONING,
        **sampling,
    )


def fetch_chunks(collection_name: str | None, source_audio: str, chunk_ids: list[int],
                 client: QdrantClient | None = None) -> dict:
    """The stored chunks of one audio file with the given chunk ids, as {chunk_id: Document}."""
    from langchain_core.documents import Document

    client = client or get_client()
    points, _ = client.scroll(
        collection_name=collection_name or settings.QDRANT_COLLECTION,
        scroll_filter=models.Filter(must=[
            models.FieldCondition(key="metadata.source_audio", match=models.MatchValue(value=source_audio)),
            models.FieldCondition(key="metadata.chunk_id", match=models.MatchAny(any=list(chunk_ids))),
        ]),
        limit=max(len(chunk_ids), 1), with_payload=True, with_vectors=False)
    return {p.payload["metadata"]["chunk_id"]: Document(page_content=p.payload["page_content"],
                                                        metadata=p.payload["metadata"]) for p in points}


def has_source_audio(filename: str, client: QdrantClient | None = None,
                     collection_name: str | None = None) -> bool:
    """True if any chunk transcribed from `filename` is already indexed."""
    client = client or get_client()
    collection_name = collection_name or settings.QDRANT_COLLECTION
    if not client.collection_exists(collection_name):
        return False
    result = client.count(
        collection_name=collection_name,
        count_filter=models.Filter(must=[
            models.FieldCondition(key="metadata.source_audio", match=models.MatchValue(value=filename)),
        ]),
        exact=True,
    )
    return result.count > 0
