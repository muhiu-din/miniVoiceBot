import database

from pathlib import Path

from tempfile import TemporaryDirectory

from database import init_db

from knowledge_store import (

    create_document,

    save_processed_knowledge,

    delete_document
)

from retriever import retrieve

from bm25 import tokenize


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


    tenant_a = "test_user_A"

    tenant_b = "test_user_B"


    # ============================
    # USER A KNOWLEDGE
    # ============================

    doc_a = add_knowledge(

        tenant_a,

        "Personal profile",

        [

            "Ali specializes in Python and machine learning.",

            "Ali studies AI at Air University.",

            "Ali uses Python for backend development.",

            "Ali prefers communicating in Urdu."

        ]
    )


    # ============================
    # USER B KNOWLEDGE
    # ============================

    doc_b = add_knowledge(

        tenant_b,

        "Business profile",

        [

            "Ahmed owns a clothing business.",

            "Ahmed's business is located in Lahore.",

            "Ahmed uses Python for inventory management."

        ]
    )


    # ============================
    # RETRIEVAL TEST
    # ============================

    results = retrieve(

        tenant_id=tenant_a,

        query="Python backend",

        top_k=3
    )


    print("\nUSER A SEARCH RESULTS:")


    for index, result in enumerate(

        results,

        start=1

    ):

        print(

            f"\nRank {index}: "

            f"{result['bm25_score']:.4f}"

        )

        print(result["content"])


    assert len(results) > 0

    assert "backend development" in (
        results[0]["content"]
    )

    print("\nPASS: Relevant chunk ranked first")


    # ============================
    # TENANT ISOLATION
    # ============================

    assert all(

        result["document_id"] == doc_a["id"]

        for result in results
    )


    print("PASS: Tenant A results isolated")


    results_b = retrieve(

        tenant_id=tenant_b,

        query="Python",

        top_k=5
    )


    assert len(results_b) > 0


    assert all(

        result["document_id"] == doc_b["id"]

        for result in results_b
    )


    print("PASS: Tenant B results isolated")


    # ============================
    # CROSS-TENANT SEARCH
    # ============================

    forbidden = retrieve(

        tenant_id=tenant_a,

        query="Lahore",

        top_k=5
    )


    assert forbidden == []


    print("PASS: Cross-tenant knowledge not retrieved")


    # ============================
    # EMPTY TENANT
    # ============================

    assert retrieve(

        tenant_id="unknown_user",

        query="Python"

    ) == []


    print("PASS: Empty tenant handled")


    # ============================
    # UNKNOWN TERM
    # ============================

    assert retrieve(

        tenant_id=tenant_a,

        query="xyznonexistent"

    ) == []


    print("PASS: Unknown term handled")


    # ============================
    # MULTILINGUAL TOKENIZATION
    # ============================

    urdu_tokens = tokenize(
        "میرا نام علی ہے۔"
    )


    assert "علی" in urdu_tokens


    print("PASS: Urdu tokenization")


    # ============================
    # DELETED KNOWLEDGE
    # ============================

    assert delete_document(

        tenant_a,

        doc_a["id"]
    )


    assert retrieve(

        tenant_id=tenant_a,

        query="Python"

    ) == []


    print("PASS: Deleted knowledge not retrieved")


    print("\nAll BM25 retrieval tests passed!")


if __name__ == "__main__":

    original_path = database.DB_PATH


    with TemporaryDirectory() as temp:

        database.DB_PATH = (

            Path(temp) / "retriever_test.db"
        )


        try:

            run_tests()


        finally:

            database.DB_PATH = original_path