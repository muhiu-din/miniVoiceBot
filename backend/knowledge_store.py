from uuid import uuid4
import json
from database import get_db


# ============================
# REGISTER TENANT
# ============================

def ensure_tenant(tenant_id: str):

    with get_db() as db:

        db.execute(

            """
            INSERT INTO tenants (id)
            VALUES (?)
            ON CONFLICT(id) DO NOTHING
            """,

            (tenant_id,)
        )


# ============================
# CREATE DOCUMENT
# ============================

def create_document(

    tenant_id: str,

    title: str,

    raw_text: str

):

    document_id = str(uuid4())


    with get_db() as db:

        db.execute(

            """
            INSERT INTO tenants (id)
            VALUES (?)
            ON CONFLICT(id) DO NOTHING
            """,

            (tenant_id,)
        )


        db.execute(

            """
            INSERT INTO documents (
                id,
                tenant_id,
                title,
                raw_text
            )
            VALUES (?, ?, ?, ?)
            """,

            (
                document_id,
                tenant_id,
                title,
                raw_text
            )
        )


    return {

        "id": document_id,

        "tenant_id": tenant_id,

        "title": title,

        "raw_text": raw_text
    }


# ============================
# GET ALL TENANT DOCUMENTS
# ============================

def list_documents(tenant_id: str):

    with get_db() as db:

        rows = db.execute(

            """
            SELECT *
            FROM documents
            WHERE tenant_id = ?
            ORDER BY created_at DESC
            """,

            (tenant_id,)

        ).fetchall()


    return [
        dict(row)
        for row in rows
    ]


# ============================
# GET SINGLE DOCUMENT
# ============================

def get_document(

    tenant_id: str,

    document_id: str

):

    with get_db() as db:

        row = db.execute(

            """
            SELECT *
            FROM documents
            WHERE tenant_id = ?
              AND id = ?
            """,

            (
                tenant_id,
                document_id
            )

        ).fetchone()


    return dict(row) if row else None


# ============================
# DELETE DOCUMENT
# ============================

def delete_document(

    tenant_id: str,

    document_id: str

):

    with get_db() as db:

        cursor = db.execute(

            """
            DELETE FROM documents
            WHERE tenant_id = ?
              AND id = ?
            """,

            (
                tenant_id,
                document_id
            )
        )


        deleted = cursor.rowcount > 0


    return deleted

# ============================
# UPDATE DOCUMENT
# ============================

def update_document(

    tenant_id: str,

    document_id: str,

    title: str | None = None,

    raw_text: str | None = None

):

    with get_db() as db:

        db.execute("BEGIN IMMEDIATE")

        document = db.execute(

            """
            SELECT *
            FROM documents
            WHERE tenant_id = ?
              AND id = ?
            """,

            (
                tenant_id,
                document_id
            )

        ).fetchone()


        if document is None:

            return None


        new_title = (
            title
            if title is not None
            else document["title"]
        )


        new_text = (
            raw_text
            if raw_text is not None
            else document["raw_text"]
        )


        db.execute(

            """
            UPDATE documents
            SET title = ?,
                raw_text = ?
            WHERE tenant_id = ?
              AND id = ?
            """,

            (
                new_title,
                new_text,
                tenant_id,
                document_id
            )
        )


        # Invalidate derived knowledge

        if new_text != document["raw_text"]:

            db.execute(

                """
                DELETE FROM facts
                WHERE tenant_id = ?
                  AND document_id = ?
                """,

                (
                    tenant_id,
                    document_id
                )
            )


            db.execute(

                """
                DELETE FROM chunks
                WHERE tenant_id = ?
                  AND document_id = ?
                """,

                (
                    tenant_id,
                    document_id
                )
            )


        updated = db.execute(

            """
            SELECT *
            FROM documents
            WHERE tenant_id = ?
              AND id = ?
            """,

            (
                tenant_id,
                document_id
            )

        ).fetchone()


        return dict(updated)


# ============================
# STORE PROCESSED KNOWLEDGE
# ============================

def save_processed_knowledge(

    tenant_id,

    document_id,

    source_text,

    facts,

    chunks

):

    with get_db() as db:

        db.execute("BEGIN IMMEDIATE")


        document = db.execute(

            """
            SELECT raw_text
            FROM documents
            WHERE tenant_id = ?
              AND id = ?
            """,

            (
                tenant_id,
                document_id
            )

        ).fetchone()


        if document is None:

            raise ValueError(
                "Document not found"
            )


        if document["raw_text"] != source_text:

            raise ValueError(
                "Document changed during processing"
            )


        # Remove previously generated facts

        db.execute(

            """
            DELETE FROM facts
            WHERE tenant_id = ?
              AND document_id = ?
            """,

            (
                tenant_id,
                document_id
            )
        )


        # Remove previously generated chunks

        db.execute(

            """
            DELETE FROM chunks
            WHERE tenant_id = ?
              AND document_id = ?
            """,

            (
                tenant_id,
                document_id
            )
        )


        # Insert extracted facts

        db.executemany(

            """
            INSERT INTO facts (

                id,
                tenant_id,
                document_id,
                fact_json

            )
            VALUES (?, ?, ?, ?)
            """,

            [

                (

                    str(uuid4()),

                    tenant_id,

                    document_id,

                    json.dumps(
                        fact,
                        ensure_ascii=False
                    )

                )

                for fact in facts

            ]
        )


        # Insert searchable chunks

        db.executemany(

            """
            INSERT INTO chunks (

                id,
                tenant_id,
                document_id,
                content

            )
            VALUES (?, ?, ?, ?)
            """,

            [

                (

                    str(uuid4()),

                    tenant_id,

                    document_id,

                    chunk

                )

                for chunk in chunks

            ]
        )


    return {

        "document_id": document_id,

        "facts_count": len(facts),

        "chunks_count": len(chunks)
    }


# ============================
# LIST TENANT FACTS
# ============================

def list_facts(tenant_id):

    with get_db() as db:

        rows = db.execute(

            """
            SELECT id, document_id, fact_json
            FROM facts
            WHERE tenant_id = ?
            """,

            (tenant_id,)

        ).fetchall()


    return [

        {

            "id": row["id"],

            "document_id": row["document_id"],

            "fact": json.loads(
                row["fact_json"]
            )

        }

        for row in rows

    ]


# ============================
# LIST TENANT CHUNKS
# ============================

def list_chunks(tenant_id):

    with get_db() as db:

        rows = db.execute(

            """
            SELECT id, document_id, content
            FROM chunks
            WHERE tenant_id = ?
            """,

            (tenant_id,)

        ).fetchall()


    return [
        dict(row)
        for row in rows
    ]