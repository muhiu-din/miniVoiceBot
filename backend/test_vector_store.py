import database
import vector_store
import chromadb

from pathlib import Path
from tempfile import TemporaryDirectory

from database import init_db

from knowledge_store import (

    create_document,

    save_processed_knowledge,

    delete_document
)

from vector_store import (

    collection_name,

    sync_tenant_vectors,

    get_collection
)

from vector_retriever import (
    vector_retrieve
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


    tenant_a = "test_user_A"

    tenant_b = "test_user_B"


    doc_a = add_knowledge(

        tenant_a,

        "Personal profile",

        [

            "Ali works as a physician at a hospital.",

            "Ali enjoys programming in Python.",

            "Ali prefers communicating in Urdu."

        ]
    )


    doc_b = add_knowledge(

        tenant_b,

        "Business profile",

        [

            "Ahmed owns a clothing business.",

            "Ahmed operates a hospital in Lahore."

        ]
    )


    # ============================
    # COLLECTION ISOLATION
    # ============================

    assert collection_name(tenant_a) != (
        collection_name(tenant_b)
    )

    print("PASS: Independent tenant collections")


    # ============================
    # INITIAL SYNCHRONIZATION
    # ============================

    result_a = sync_tenant_vectors(
        tenant_a
    )

    result_b = sync_tenant_vectors(
        tenant_b
    )


    assert result_a["new_vectors"] == 3

    assert result_b["new_vectors"] == 2


    print("PASS: Initial vector indexing")


    # ============================
    # NO DUPLICATE EMBEDDINGS
    # ============================

    repeated = sync_tenant_vectors(
        tenant_a
    )


    assert repeated["new_vectors"] == 0

    assert repeated["stored_vectors"] == 3

    print("PASS: Existing embeddings reused")


    # ============================
    # SEMANTIC RETRIEVAL
    # ============================

    results = vector_retrieve(

        tenant_id=tenant_a,

        query="Does Ali work as a doctor?",

        top_k=3
    )


    print("\nVECTOR SEARCH RESULTS:")


    for result in results:

        print(

            round(
                result["semantic_score"],
                4
            ),

            result["content"]
        )


    assert len(results) > 0

    assert "physician" in results[0]["content"]

    print("\nPASS: Semantic relevance")


    # ============================
    # TENANT ISOLATION
    # ============================

    assert all(

        item["document_id"] == doc_a["id"]

        for item in results
    )

    print("PASS: Tenant A results isolated")


    results_b = vector_retrieve(

        tenant_id=tenant_b,

        query="Hospital",

        top_k=3
    )


    assert results_b

    assert all(

        item["document_id"] == doc_b["id"]

        for item in results_b
    )

    print("PASS: Tenant B results isolated")


    # ============================
    # PERSISTENT STORAGE
    # ============================

    second_client = chromadb.PersistentClient(

        path=str(
            vector_store.VECTOR_DB_PATH
        )
    )


    collection = second_client.get_collection(

        name=collection_name(tenant_a),

        embedding_function=None
    )


    assert collection.count() == 3

    print("PASS: Stored vectors accessible to second client")


    # ============================
    # DELETION SYNCHRONIZATION
    # ============================

    assert delete_document(

        tenant_a,

        doc_a["id"]
    )


    result = sync_tenant_vectors(
        tenant_a
    )


    assert result["removed_vectors"] == 3

    assert result["stored_vectors"] == 0

    print("PASS: Deleted knowledge vectors removed")


    assert vector_retrieve(

        tenant_id=tenant_a,

        query="Doctor"

    ) == []


    print("PASS: Deleted knowledge not retrieved")


    assert get_collection(
        tenant_b
    ).count() == 2

    print("PASS: Other tenant remains unaffected")


    print("\nAll vector store tests passed!")


if __name__ == "__main__":

    original_db = database.DB_PATH

    original_vectors = (
        vector_store.VECTOR_DB_PATH
    )


    # Separate test directory so production
    # knowledge is never modified.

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

        vector_store.VECTOR_DB_PATH = original_vectors

        temp.cleanup()