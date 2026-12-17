from vector_store import search_vectors


def vector_retrieve(
    tenant_id: str,
    query: str,
    top_k: int = 5
):

    if not tenant_id:
        raise ValueError("Tenant identity is required")

    if not query.strip() or top_k <= 0:
        return []

    return search_vectors(
        tenant_id=tenant_id,
        query=query,
        top_k=top_k
    )