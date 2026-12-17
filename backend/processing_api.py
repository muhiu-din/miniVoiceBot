import logging

from threading import Lock

from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from auth import get_current_user

from conversation import model, tokenizer

from ingestion import ingest_document

from knowledge_store import get_document

from vector_store import sync_tenant_vectors


router = APIRouter(

    prefix="/knowledge",

    tags=["Knowledge Processing"]
)


logger = logging.getLogger(__name__)

processing_lock = Lock()


# ============================
# PROCESS DOCUMENT
# ============================

@router.post("/{document_id}/process")
def process_knowledge(

    document_id: str,

    user: dict = Depends(get_current_user)

):

    tenant_id = user["user_id"]


    # Verify ownership

    document = get_document(

        tenant_id=tenant_id,

        document_id=document_id
    )


    if document is None:

        raise HTTPException(

            status_code=404,

            detail="Document not found"
        )


    # Prevent simultaneous ingestion jobs

    acquired = processing_lock.acquire(
        blocking=False
    )


    if not acquired:

        raise HTTPException(

            status_code=409,

            detail="Knowledge processing is busy. Try again."
        )


    try:

        # Extract facts and create chunks

        result = ingest_document(

            tenant_id=tenant_id,

            document_id=document_id,

            model=model,

            tokenizer=tokenizer
        )


        # Synchronize ChromaDB with SQLite

        vector_result = sync_tenant_vectors(
            tenant_id
        )


        return {

            "status": "processed",

            **result,

            "vectors": vector_result
        }


    except ValueError as exc:

        if str(exc) == "Document changed during processing":
            raise HTTPException(
                status_code=409,
                detail="Document changed during processing. Try again."
            )

        raise HTTPException(

            status_code=422,

            detail="Unable to process document."
        )


    except Exception as exc:

        logger.error(

            "Knowledge processing failed: %s",

            type(exc).__name__
        )


        raise HTTPException(

            status_code=500,

            detail="Knowledge processing failed"
        )


    finally:

        processing_lock.release()
