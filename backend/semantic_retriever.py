import numpy as np

from embeddings import (
    embed_documents,
    embed_query
)

from knowledge_store import list_chunks


# ============================
# SEMANTIC RETRIEVAL
# ============================

def semantic_retrieve(

    tenant_id: str,

    query: str,

    top_k: int = 5

):

    if not tenant_id:

        raise ValueError(
            "Tenant identity is required"
        )


    if not query.strip() or top_k <= 0:

        return []


    # Load only authorized knowledge

    chunks = list_chunks(tenant_id)


    if not chunks:

        return []


    # Extract passage text

    texts = [

        chunk["content"]

        for chunk in chunks
    ]


    # Generate passage embeddings

    document_vectors = np.asarray(

        embed_documents(texts),

        dtype=np.float32
    )


    # Generate query embedding

    query_vector = np.asarray(

        embed_query(query),

        dtype=np.float32
    )


    # Cosine similarity via dot product

    scores = document_vectors @ query_vector


    # Rank chunks by similarity

    results = []


    for chunk, score in zip(chunks, scores):

        results.append({

            **chunk,

            "semantic_score": float(score)
        })


    results.sort(

        key=lambda item: (

            -item["semantic_score"],

            item["id"]
        )
    )


    return results[:top_k]