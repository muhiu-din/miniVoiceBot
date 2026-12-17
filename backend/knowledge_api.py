from fastapi import (

    APIRouter,

    Depends,

    HTTPException,

    Response,

    status
)

from auth import get_current_user

from schemas import (
    DocumentCreate,
    DocumentUpdate
)

from knowledge_store import (

    create_document,

    list_documents,

    get_document,

    update_document,

    delete_document
)


router = APIRouter(

    prefix="/knowledge",

    tags=["Knowledge"]
)


# ============================
# CREATE KNOWLEDGE
# ============================

@router.post(
    "",
    status_code=201
)
def create_knowledge(

    data: DocumentCreate,

    user: dict = Depends(get_current_user)

):

    tenant_id = user["user_id"]


    return create_document(

        tenant_id=tenant_id,

        title=data.title,

        raw_text=data.raw_text
    )


# ============================
# LIST KNOWLEDGE
# ============================

@router.get("")
def list_knowledge(

    user: dict = Depends(get_current_user)

):

    tenant_id = user["user_id"]


    documents = list_documents(
        tenant_id
    )


    return {

        "count": len(documents),

        "documents": documents
    }


# ============================
# GET SINGLE DOCUMENT
# ============================

@router.get("/{document_id}")
def read_knowledge(

    document_id: str,

    user: dict = Depends(get_current_user)

):

    document = get_document(

        tenant_id=user["user_id"],

        document_id=document_id
    )


    if document is None:

        raise HTTPException(

            status_code=404,

            detail="Document not found"
        )


    return document


# ============================
# UPDATE KNOWLEDGE
# ============================

@router.patch("/{document_id}")
def edit_knowledge(

    document_id: str,

    data: DocumentUpdate,

    user: dict = Depends(get_current_user)

):

    changes = data.model_dump(
        exclude_unset=True
    )


    if not changes or any(
        value is None
        for value in changes.values()
    ):

        raise HTTPException(

            status_code=422,

            detail="Provide valid fields to update"
        )


    document = update_document(

        tenant_id=user["user_id"],

        document_id=document_id,

        **changes
    )


    if document is None:

        raise HTTPException(

            status_code=404,

            detail="Document not found"
        )


    return document


# ============================
# DELETE KNOWLEDGE
# ============================

@router.delete(
    "/{document_id}",
    status_code=204
)
def remove_knowledge(

    document_id: str,

    user: dict = Depends(get_current_user)

):

    deleted = delete_document(

        tenant_id=user["user_id"],

        document_id=document_id
    )


    if not deleted:

        raise HTTPException(

            status_code=404,

            detail="Document not found"
        )


    return Response(

        status_code=status.HTTP_204_NO_CONTENT
    )