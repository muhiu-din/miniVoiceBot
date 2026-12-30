"""Use Chroma normally. Recover small collections from authorized SQLite text."""
import logging
from math import fsum

from vector_store import search_vectors

logger = logging.getLogger(__name__)


def vector_retrieve(tenant_id: str, query: str, top_k: int = 5):
    if not tenant_id:
        raise ValueError("Tenant identity is required")
    if not query.strip() or top_k <= 0:
        return []

    try:
        return search_vectors(tenant_id=tenant_id, query=query, top_k=top_k)
    except Exception as exc:
        from chromadb.errors import InternalError
        if not isinstance(exc, InternalError) or (
            "error creating hnsw segment reader: nothing found on disk"
            not in str(exc).lower()
        ):
            raise

        from knowledge_store import list_chunks
        chunks = list_chunks(tenant_id)
        # Bound CPU work during an index outage.
        if len(chunks) > 64:
            raise
        if not chunks:
            return []
        logger.warning("Chroma HNSW reader unavailable. Scoring %d SQLite chunks directly.", len(chunks))

    from embeddings import embed_documents, embed_query

    # Both embedding helpers normalize vectors, so dot product equals cosine.
    question = embed_query(query)
    vectors = embed_documents([row["content"] for row in chunks])
    results = []
    for row, vector in zip(chunks, vectors, strict=True):
        score = fsum(a * b for a, b in zip(question, vector, strict=True))
        results.append({**row, "semantic_score": score})
    results.sort(key=lambda row: (-row["semantic_score"], row["id"]))
    return results[:top_k]
