import database

import numpy as np

from pathlib import Path

from tempfile import TemporaryDirectory

from database import init_db

from embeddings import (
    embed_query,
    embed_documents
)

from knowledge_store import (

    create_document,

    save_processed_knowledge,

    delete_document
)

from semantic_retriever import (
    semantic_retrieve
)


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


def run_tests():

    init_db()


    # ============================
    # EMBEDDING TESTS
    # ============================

    vector = embed_query(
        "What are my skills?"
    )


    assert len(vector) == 384

    print("PASS: Embedding dimensions")


    norm = np.linalg.norm(vector)


    assert np.isclose(
        norm,
        1.0,
        atol=1e-5
    )

    print("PASS: Embedding normalization")


    vectors = embed_documents([

        "I specialize in Python.",

        "I work as a software engineer."

    ])


    assert np.asarray(vectors).shape == (
        2,
        384
    )

    print("PASS: Batch embedding shape")


    # ============================
    # CREATE TENANT KNOWLEDGE
    # ============================

    tenant_a = "test_user_A"

    tenant_b = "test_user_B"


    doc_a = add_knowledge(

        tenant_a,

        "Personal profile",

        [

            "Ali works as a physician at a hospital.",

            "Ali enjoys programming in Python.",

            "Ali studies artificial intelligence.",

            "Ali prefers communicating in Urdu."

        ]
    )


    doc_b = add_knowledge(

        tenant_b,

        "Business profile",

        [

            "Ahmed owns a clothing business.",

            "Ahmed operates a hospital in Lahore.",

            "Ahmed uses software for inventory management."

        ]
    )


    # ============================
    # SEMANTIC SEARCH
    # ============================

    results = semantic_retrieve(

        tenant_id=tenant_a,

        query="Does Ali work as a doctor?",

        top_k=3
    )


    print("\nSEMANTIC SEARCH RESULTS:")


    for index, result in enumerate(
        results,
        start=1
    ):

        print(

            f"\nRank {index}: "

            f"{result['semantic_score']:.4f}"
        )

        print(result["content"])


    assert len(results) > 0

    assert "physician" in results[0]["content"]

    print("\nPASS: Semantic relevance")


    # ============================
    # TENANT A ISOLATION
    # ============================

    assert all(

        result["document_id"] == doc_a["id"]

        for result in results
    )

    print("PASS: Tenant A results isolated")


    # ============================
    # TENANT B ISOLATION
    # ============================

    results_b = semantic_retrieve(

        tenant_id=tenant_b,

        query="Hospital",

        top_k=3
    )


    assert len(results_b) > 0


    assert all(

        result["document_id"] == doc_b["id"]

        for result in results_b
    )

    print("PASS: Tenant B results isolated")


    # ============================
    # MULTILINGUAL SEARCH
    # ============================

    urdu_results = semantic_retrieve(

        tenant_id=tenant_a,

        query="علی کس زبان میں بات کرنا پسند کرتا ہے؟",

        top_k=3
    )


    print("\nURDU QUERY RESULTS:")


    for result in urdu_results:

        print(

            round(
                result["semantic_score"],
                4
            ),

            result["content"]
        )


    assert all(

        result["document_id"] == doc_a["id"]

        for result in urdu_results
    )

    print("PASS: Multilingual tenant isolation")


    # ============================
    # EMPTY TENANT
    # ============================

    assert semantic_retrieve(

        tenant_id="unknown_user",

        query="Python"

    ) == []

    print("PASS: Empty tenant handled")


    # ============================
    # DELETE KNOWLEDGE
    # ============================

    assert delete_document(

        tenant_a,

        doc_a["id"]
    )


    assert semantic_retrieve(

        tenant_id=tenant_a,

        query="Physician"

    ) == []

    print("PASS: Deleted knowledge not retrieved")


    print("\nAll semantic retrieval tests passed!")


if __name__ == "__main__":

    original_path = database.DB_PATH


    with TemporaryDirectory() as temp:

        database.DB_PATH = (

            Path(temp) / "semantic_test.db"
        )


        try:

            run_tests()


        finally:

            database.DB_PATH = original_path