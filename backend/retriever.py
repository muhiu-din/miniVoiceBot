from bm25 import BM25

from knowledge_store import list_chunks


# ============================
# TENANT-SPECIFIC RETRIEVAL
# ============================

def retrieve(

    tenant_id: str,

    query: str,

    top_k: int = 5

):

    if not tenant_id:

        raise ValueError(
            "Tenant identity is required"
        )


    if not query.strip():

        return []


    # Retrieve only the current tenant's chunks

    chunks = list_chunks(
        tenant_id
    )


    if not chunks:

        return []


    # Build a tenant-specific BM25 index

    index = BM25(

        documents=chunks,

        k1=1.5,

        b=0.75
    )


    # Search only this tenant's knowledge

    results = index.search(

        query=query,

        top_k=top_k
    )


    return results