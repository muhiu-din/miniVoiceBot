import hashlib

from pathlib import Path
from functools import lru_cache
from threading import RLock

import chromadb

from embeddings import (
    embed_documents,
    embed_query
)

from knowledge_store import list_chunks


BASE_DIR = Path(__file__).resolve().parent.parent

VECTOR_DB_PATH = BASE_DIR / "data" / "vector_db"

vector_lock = RLock()


# ============================
# PERSISTENT CLIENT
# ============================

@lru_cache(maxsize=1)
def get_vector_client():

    VECTOR_DB_PATH.mkdir(
        parents=True,
        exist_ok=True
    )

    return chromadb.PersistentClient(
        path=str(VECTOR_DB_PATH)
    )


# ============================
# TENANT COLLECTION NAME
# ============================

def collection_name(tenant_id: str):

    if not tenant_id:
        raise ValueError("Tenant identity is required")

    digest = hashlib.sha256(
        tenant_id.encode("utf-8")
    ).hexdigest()

    return f"tenant_{digest}"


# ============================
# GET TENANT COLLECTION
# ============================

def get_collection(tenant_id: str):

    client = get_vector_client()

    return client.get_or_create_collection(

        name=collection_name(tenant_id),

        embedding_function=None,

        configuration={
            "hnsw": {
                "space": "cosine"
            }
        }
    )


# ============================
# SYNCHRONIZE TENANT VECTORS
# ============================

def sync_tenant_vectors(tenant_id: str):

    with vector_lock:

        collection = get_collection(tenant_id)

        chunks = list_chunks(tenant_id)

        existing = collection.get(include=[])

        existing_ids = set(existing["ids"])

        current_ids = {
            chunk["id"]
            for chunk in chunks
        }

        # Remove outdated vectors

        stale_ids = existing_ids - current_ids

        if stale_ids:

            collection.delete(
                ids=list(stale_ids)
            )

        # Find chunks that need embeddings

        missing = [
            chunk
            for chunk in chunks
            if chunk["id"] not in existing_ids
        ]

        batch_size = 32

        for start in range(
            0,
            len(missing),
            batch_size
        ):

            batch = missing[
                start:start + batch_size
            ]

            texts = [
                chunk["content"]
                for chunk in batch
            ]

            vectors = embed_documents(texts)

            collection.upsert(

                ids=[
                    chunk["id"]
                    for chunk in batch
                ],

                documents=texts,

                embeddings=vectors,

                metadatas=[
                    {
                        "tenant_id": tenant_id,

                        "document_id":
                            chunk["document_id"]
                    }
                    for chunk in batch
                ]
            )

        return {

            "total_chunks": len(chunks),

            "new_vectors": len(missing),

            "removed_vectors": len(stale_ids),

            "stored_vectors": collection.count()
        }


# ============================
# VECTOR SEARCH
# ============================

def search_vectors(
    tenant_id: str,
    query: str,
    top_k: int = 5
):

    if not tenant_id:
        raise ValueError("Tenant identity is required")

    if not query.strip() or top_k <= 0:
        return []

    with vector_lock:

        sync_tenant_vectors(tenant_id)

        collection = get_collection(tenant_id)

        count = collection.count()

        if count == 0:
            return []

        query_vector = embed_query(query)

        result = collection.query(

            query_embeddings=[query_vector],

            n_results=min(top_k, count),

            where={
                "tenant_id": tenant_id
            },

            include=[
                "metadatas",
                "distances"
            ]
        )

        # Verify ownership using SQLite

        authorized_chunks = {
            chunk["id"]: chunk
            for chunk in list_chunks(tenant_id)
        }

        results = []

        for chunk_id, metadata, distance in zip(

            result["ids"][0],

            result["metadatas"][0],

            result["distances"][0]
        ):

            if metadata is None:
                continue

            if metadata.get("tenant_id") != tenant_id:
                continue

            chunk = authorized_chunks.get(chunk_id)

            if chunk is None:
                continue

            if (
                metadata.get("document_id")
                != chunk["document_id"]
            ):
                continue

            results.append({

                **chunk,

                "semantic_score":
                    1.0 - float(distance)
            })

        return results