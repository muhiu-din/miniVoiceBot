import math
import database
import vector_store

from pathlib import Path
from tempfile import TemporaryDirectory

from database import init_db

from knowledge_store import (

    create_document,

    save_processed_knowledge,

    delete_document

)

from rrf import reciprocal_rank_fusion

from hybrid_retriever import hybrid_retrieve


# ============================
# TEST RRF MATHEMATICS
# ============================

def test_rrf():

    bm25_results = [

        {"id": "A", "content": "Chunk A"},

        {"id": "C", "content": "Chunk C"},

        {"id": "B", "content": "Chunk B"}

    ]


    semantic_results = [

        {"id": "B", "content": "Chunk B"},

        {"id": "A", "content": "Chunk A"},

        {"id": "D", "content": "Chunk D"}

    ]


    results = reciprocal_rank_fusion(

        [
            bm25_results,
            semantic_results
        ],

        k=60,

        top_k=4

    )


    assert [

        item["id"]

        for item in results

    ] == ["A", "B", "C", "D"]


    expected_score = (
        1 / 61 + 1 / 62
    )


    assert math.isclose(

        results[0]["rrf_score"],

        expected_score

    )


    print("PASS: RRF mathematics")

    print("PASS: RRF ranking and deduplication")


    assert reciprocal_rank_fusion(
        [[], []]
    ) == []


    print("PASS: Empty rankings handled")


# ============================
# ADD TEST KNOWLEDGE
# ============================

def add_knowledge(

    tenant_id,

    title,

    chunks

):

    raw_text = "\n".join(chunks)


    document = create_document(

        tenant_id=tenant_id,

        title=title,

        raw_text=raw_text

    )


    save_processed_knowledge(

        tenant_id=tenant_id,

        document_id=document["id"],

        source_text=raw_text,

        facts=[],

        chunks=chunks

    )


    return document


# ============================
# TEST HYBRID RETRIEVAL
# ============================

def run_tests():

    test_rrf()

    init_db()


    tenant_a = "test_user_A"

    tenant_b = "test_user_B"


    doc_a = add_knowledge(

        tenant_a,

        "Personal profile",

        [

            "Ali works as a physician at a hospital.",

            "Ali specializes in Python and machine learning.",

            "Ali uses an RTX 4050 GPU.",

            "Ali prefers communicating in Urdu.",

            "Ali studies at Air University."

        ]

    )


    doc_b = add_knowledge(

        tenant_b,

        "Business profile",

        [

            "Ahmed owns a clothing business.",

            "Ahmed operates a hospital in Lahore.",

            "Ahmed uses Python for inventory management."

        ]

    )


    queries = [

        "Does Ali work as a doctor?",

        "RTX 4050",

        "Python machine learning",

        "علی کس زبان میں بات کرنا پسند کرتا ہے؟"

    ]


    for query in queries:


        print(f"\nQUERY: {query}")


        results = hybrid_retrieve(

            tenant_id=tenant_a,

            query=query,

            top_k=3

        )


        assert results


        assert all(

            item["document_id"] == doc_a["id"]

            for item in results

        )


        for rank, item in enumerate(

            results,

            start=1

        ):

            print(f"\nRank {rank}")

            print(item["content"])


            print(

                "BM25:",

                item.get("bm25_score")

            )


            print(

                "Semantic:",

                item.get("semantic_score")

            )


            print(

                "RRF:",

                round(item["rrf_score"], 6)

            )


    print("\nPASS: Tenant A hybrid retrieval")


    # Verify Tenant B isolation

    results_b = hybrid_retrieve(

        tenant_id=tenant_b,

        query="Python",

        top_k=5

    )


    assert results_b


    assert all(

        item["document_id"] == doc_b["id"]

        for item in results_b

    )


    print("PASS: Tenant B hybrid retrieval")


    # Verify empty tenant

    assert hybrid_retrieve(

        tenant_id="unknown_user",

        query="Python"

    ) == []


    print("PASS: Empty tenant handled")


    # Verify deletion

    assert delete_document(

        tenant_a,

        doc_a["id"]

    )


    assert hybrid_retrieve(

        tenant_id=tenant_a,

        query="Python"

    ) == []


    print("PASS: Deleted knowledge not retrieved")


    assert hybrid_retrieve(

        tenant_id=tenant_b,

        query="Python"

    )


    print("PASS: Other tenant unaffected")


    print("\nAll hybrid retrieval tests passed!")


if __name__ == "__main__":

    original_db = database.DB_PATH

    original_vectors = (
        vector_store.VECTOR_DB_PATH
    )


    temp = TemporaryDirectory(
        ignore_cleanup_errors=True
    )


    try:

        directory = Path(temp.name)


        database.DB_PATH = (
            directory / "test.db"
        )


        vector_store.VECTOR_DB_PATH = (
            directory / "vectors"
        )


        vector_store.get_vector_client.cache_clear()


        run_tests()


    finally:

        vector_store.get_vector_client.cache_clear()


        database.DB_PATH = original_db


        vector_store.VECTOR_DB_PATH = (
            original_vectors
        )


        temp.cleanup()