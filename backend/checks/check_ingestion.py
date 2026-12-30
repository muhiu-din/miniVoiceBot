import json

import database

from pathlib import Path

from tempfile import TemporaryDirectory

from database import init_db

from conversation import model, tokenizer

from knowledge_store import (

    create_document,

    list_facts,

    list_chunks,

    delete_document
)

from ingestion import ingest_document


def run_tests():

    init_db()


    tenant_a = "test_user_A"

    tenant_b = "test_user_B"


    document = create_document(

        tenant_id=tenant_a,

        title="Personal Profile",

        raw_text="""

My name is Ali.

I study Artificial Intelligence at Air University.

I specialize in Python, Next.js and machine learning.

I prefer communicating in Urdu.

I want to become an AI engineer.

        """.strip()

    )


    result = ingest_document(

        tenant_a,

        document["id"],

        model,

        tokenizer
    )


    print("\nINGESTION RESULT:")

    print(json.dumps(result, indent=4))


    facts = list_facts(tenant_a)

    chunks = list_chunks(tenant_a)


    assert len(facts) > 0

    assert len(chunks) > 0


    print("\nEXTRACTED FACTS:")


    for fact in facts:

        print(

            json.dumps(

                fact["fact"],

                indent=4,

                ensure_ascii=False
            )
        )


    print("\nSEARCHABLE CHUNKS:")


    for index, chunk in enumerate(

        chunks,

        start=1

    ):

        print(

            f"\nChunk {index}: "

            f"{chunk['content']}"
        )


    # Test tenant isolation

    assert list_facts(tenant_b) == []

    assert list_chunks(tenant_b) == []


    print("\nPASS: Tenant isolation")


    # Unauthorized ingestion attempt

    try:

        ingest_document(

            tenant_b,

            document["id"],

            model,

            tokenizer
        )


    except ValueError:

        print(
            "PASS: Unauthorized ingestion blocked"
        )


    else:

        raise AssertionError(
            "Cross-tenant ingestion allowed"
        )


    # Test derived knowledge deletion

    assert delete_document(

        tenant_a,

        document["id"]

    )


    assert list_facts(tenant_a) == []

    assert list_chunks(tenant_a) == []


    print("PASS: Derived knowledge deleted")

    print("\nAll ingestion tests passed!")


if __name__ == "__main__":

    original_path = database.DB_PATH


    with TemporaryDirectory() as temp:

        database.DB_PATH = (

            Path(temp) / "ingestion_test.db"
        )


        try:

            run_tests()


        finally:

            database.DB_PATH = original_path