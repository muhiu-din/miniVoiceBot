import database

import sqlite3

from tempfile import TemporaryDirectory

from pathlib import Path

from database import init_db, get_db

from knowledge_store import (

    create_document,

    list_documents,

    get_document,

    delete_document
)


def run_tests():

    init_db()


    tenant_a = "test_user_A"

    tenant_b = "test_user_B"


    # Create documents

    doc_a = create_document(

        tenant_id=tenant_a,

        title="AI Experience",

        raw_text="I work as an AI Engineer."
    )


    doc_b = create_document(

        tenant_id=tenant_b,

        title="Private Business",

        raw_text="My business revenue is private."
    )


    print("\nTesting document creation...")

    assert doc_a["tenant_id"] == tenant_a

    assert doc_b["tenant_id"] == tenant_b

    print("PASS: Documents created")


    # Test tenant-specific listing

    documents_a = list_documents(tenant_a)

    documents_b = list_documents(tenant_b)


    assert len(documents_a) == 1

    assert len(documents_b) == 1

    assert documents_a[0]["id"] == doc_a["id"]

    assert documents_b[0]["id"] == doc_b["id"]

    print("PASS: Tenant-specific listing")


    # Test authorized access

    own_document = get_document(

        tenant_a,

        doc_a["id"]
    )


    assert own_document is not None

    print("PASS: Authorized document access")


    # Test unauthorized access

    stolen_document = get_document(

        tenant_a,

        doc_b["id"]
    )


    assert stolen_document is None

    print("PASS: Cross-tenant read blocked")


    # Test unauthorized deletion

    deleted = delete_document(

        tenant_a,

        doc_b["id"]
    )


    assert deleted is False

    assert get_document(
        tenant_b,
        doc_b["id"]
    ) is not None

    print("PASS: Cross-tenant deletion blocked")


    # Test database-level ownership constraint

    try:

        with get_db() as db:

            db.execute(

                """
                INSERT INTO chunks (
                    id,
                    tenant_id,
                    document_id,
                    content
                )
                VALUES (?, ?, ?, ?)
                """,

                (
                    "invalid_chunk",
                    tenant_a,
                    doc_b["id"],
                    "Unauthorized association"
                )
            )

    except sqlite3.IntegrityError:

        print(
            "PASS: Cross-tenant chunk insertion blocked"
        )

    else:

        raise AssertionError(
            "Database allowed invalid tenant association"
        )


    # Test cascade deletion

    with get_db() as db:

        db.execute(

            """
            INSERT INTO chunks (
                id,
                tenant_id,
                document_id,
                content
            )
            VALUES (?, ?, ?, ?)
            """,

            (
                "valid_chunk",
                tenant_a,
                doc_a["id"],
                "I work as an AI Engineer."
            )
        )


    assert delete_document(

        tenant_a,

        doc_a["id"]

    ) is True


    with get_db() as db:

        row = db.execute(

            """
            SELECT *
            FROM chunks
            WHERE id = ?
            """,

            ("valid_chunk",)

        ).fetchone()


    assert row is None

    print("PASS: Cascade deletion")


    print("\nAll database tests passed!")


if __name__ == "__main__":

    original_path = database.DB_PATH

    with TemporaryDirectory() as temp:

        database.DB_PATH = (
            Path(temp) / "test.db"
        )

        try:

            run_tests()

        finally:

            database.DB_PATH = original_path