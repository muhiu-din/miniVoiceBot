"""Shared policy retrieval. Only pass a server-authorized tenant ID."""
from time import perf_counter

from relevance_filter import filter_relevant_chunks


def retrieve_company(query: str, *, tenant: str) -> dict:
    if not tenant or not tenant.strip():
        raise ValueError("Missing authorized company")
    from hybrid_retriever import hybrid_retrieve

    start = perf_counter()
    matches = hybrid_retrieve(tenant_id=tenant, query=query, top_k=5)
    retrieved = perf_counter()
    evaluation = filter_relevant_chunks(matches)
    filtered = perf_counter()

    # Keep the text separate from the metadata used by the QA evaluator.
    sources = []
    passages = []
    for item in evaluation["accepted"]:
        source = {
            "chunk_id": item["id"],
            "document_id": item["document_id"],
            "bm25_score": item.get("bm25_score"),
            "semantic_score": item.get("semantic_score"),
            "rrf_score": item["rrf_score"],
        }
        sources.append(source)
        passages.append({**source, "content": item["content"]})

    artifact = {
        "retrieval_mode": "company_hybrid",
        "decision": evaluation["decision"],
        "threshold": evaluation["threshold"],
        "best_semantic_score": evaluation["best_semantic_score"],
        "retrieved_count": evaluation["retrieved_count"],
        "accepted_count": evaluation["accepted_count"],
        "rejected_count": evaluation["rejected_count"],
        "rejected_sources": evaluation["rejected"],
        "accepted_sources": sources,
    }
    return {
        "success": True,
        "query": query,
        "found": evaluation["found"],
        "decision": evaluation["decision"],
        "source_count": len(passages),
        "passages": passages,
        "qa_artifact": artifact,
        "retrieval_latency_seconds": round(retrieved - start, 4),
        "filter_latency_seconds": round(filtered - retrieved, 6),
        "total_latency_seconds": round(perf_counter() - start, 4),
    }
