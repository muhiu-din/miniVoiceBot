from retriever import retrieve

from vector_retriever import vector_retrieve

from rrf import reciprocal_rank_fusion

from knowledge_store import list_chunks


CANDIDATE_K = 10

FINAL_K = 5

RRF_K = 60


def hybrid_retrieve(

    tenant_id: str,

    query: str,

    top_k: int = FINAL_K

):

    if not tenant_id:

        raise ValueError(
            "Tenant identity is required"
        )


    if not query.strip() or top_k <= 0:

        return []


    candidate_k = max(
        CANDIDATE_K,
        top_k
    )


    # Lexical retrieval

    bm25_results = retrieve(

        tenant_id=tenant_id,

        query=query,

        top_k=candidate_k
    )


    # Semantic retrieval

    semantic_results = vector_retrieve(

        tenant_id=tenant_id,

        query=query,

        top_k=candidate_k
    )


    # Fuse both rankings

    fused_results = reciprocal_rank_fusion(

        result_lists=[

            bm25_results,

            semantic_results

        ],

        k=RRF_K,

        top_k=2 * candidate_k
    )


    # Final tenant ownership validation

    authorized_chunks = {

        chunk["id"]: chunk

        for chunk in list_chunks(tenant_id)

    }


    results = []


    for item in fused_results:


        chunk = authorized_chunks.get(
            item["id"]
        )


        if chunk is None:

            continue


        if (

            chunk["document_id"]
            != item["document_id"]

        ):

            continue


        result = {

            **item,

            **chunk

        }


        results.append(result)


        if len(results) >= top_k:

            break


    return results