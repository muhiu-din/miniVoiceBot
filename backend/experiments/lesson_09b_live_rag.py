import json
import time
import sys

from pathlib import Path
from uuid import uuid4

from fastapi import (
    FastAPI,
    Depends,
    HTTPException
)

from fastapi.middleware.cors import CORSMiddleware

from pydantic import (
    BaseModel,
    ConfigDict,
    Field
)

from langchain_core.messages import ToolMessage


# ==========================================
# 1. CONFIGURE IMPORT PATHS
# ==========================================

EXPERIMENT_DIRECTORY = Path(
    __file__
).resolve().parent

BACKEND_DIRECTORY = EXPERIMENT_DIRECTORY.parent


for directory in [
    EXPERIMENT_DIRECTORY,
    BACKEND_DIRECTORY
]:

    if str(directory) not in sys.path:

        sys.path.insert(
            0,
            str(directory)
        )


# Import existing CSRvoiceBot authentication
from auth import (
    get_current_user,
    AUTHORIZED_PARTIES
)

# Import our LangChain RAG wrapper
from csr_rag_tools import (
    create_personal_knowledge_tool
)


# ==========================================
# 2. CREATE EXPERIMENTAL FASTAPI APP
# ==========================================

app = FastAPI(
    title="CSRvoiceBot CSR RAG Experiment",
    version="1.0.0"
)


# Only allow authorized local development origins.
local_origins = [
    origin
    for origin in AUTHORIZED_PARTIES
    if origin.startswith(
        (
            "http://localhost:",
            "http://127.0.0.1:"
        )
    )
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=local_origins,
    allow_credentials=False,
    allow_methods=["POST"],
    allow_headers=[
        "Authorization",
        "Content-Type"
    ]
)


# ==========================================
# 3. DEFINE REQUEST SCHEMA
# ==========================================

class KnowledgeRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    query: str = Field(
        min_length=1,
        max_length=500
    )


# ==========================================
# 4. HEALTH CHECK
# ==========================================

@app.get("/health")
def health_check():

    return {
        "status": "running",
        "service": "CSR RAG Experiment"
    }


# ==========================================
# 5. AUTHENTICATED RETRIEVAL ENDPOINT
# ==========================================

@app.post("/experiment/rag")
def test_live_retrieval(
    request: KnowledgeRequest,
    user: dict = Depends(get_current_user)
):

    # Use only the authenticated identity.
    tenant_id = user["user_id"]

    # Create a tool scoped to this user.
    knowledge_tool = (
        create_personal_knowledge_tool(
            tenant_id
        )
    )

    # Generate a unique tool request ID.
    tool_call_id = f"call_{uuid4().hex}"

    start = time.perf_counter()

    try:

        result = knowledge_tool.invoke({
            "type": "tool_call",
            "name": knowledge_tool.name,
            "args": {
                "query": request.query
            },
            "id": tool_call_id
        })

        if not isinstance(result, ToolMessage):

            raise ValueError(
                "Unexpected tool response type."
            )

        model_content = json.loads(
            result.content
        )

        artifact = result.artifact

    except Exception as error:

        print(
            "Retrieval error:",
            type(error).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="Knowledge retrieval failed."
        ) from error

    elapsed = time.perf_counter() - start

    return {
        "success": True,
        "authenticated": True,
        "tool_name": knowledge_tool.name,
        "tool_call_id": tool_call_id,
        "model_content": model_content,
        "qa_artifact": artifact,
        "retrieval_latency_seconds": round(
            elapsed,
            4
        )
    }


# ==========================================
# 6. START LOCAL DEVELOPMENT SERVER
# ==========================================

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8010
    )