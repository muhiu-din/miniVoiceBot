"""Authenticated account setup and owner-scoped company management."""
from uuid import uuid4
import logging
import os
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from auth import get_current_user
from database import get_db
from knowledge_store import delete_document, create_document, list_documents, get_document, update_document
from schemas import DocumentCreate
import json
from functools import partial
from typing import Literal
from company_retrieval import retrieve_company
from company_tool import build_company_tool
from company_generator import (
    generate_company_response
)

router = APIRouter(prefix="/companies", tags=["Company administration"])
logger = logging.getLogger(__name__)

def init_companies():
    with get_db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS support_accounts(
                user_id TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('owner','customer')),
                provider TEXT
            );
            CREATE TABLE IF NOT EXISTS csr_companies (
                id TEXT PRIMARY KEY REFERENCES tenants(id),
                name TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS csr_memberships (
                company_id TEXT NOT NULL REFERENCES csr_companies(id),
                user_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('owner', 'admin')),
                PRIMARY KEY (company_id, user_id)
            );
            CREATE TABLE IF NOT EXISTS csr_index_state(
                document_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
                status TEXT, updated TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS csr_members_by_user
                ON csr_memberships(user_id, company_id);
        """)


class CompanyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=120)


def can_initialize(user):
    if user["user_id"] != os.environ.get("MINIVOICEBOT_OWNER_ID"):
        return False
    with get_db() as db:
        return db.execute("SELECT 1 FROM csr_companies LIMIT 1").fetchone() is None


@router.post("/initialize", status_code=201)
def initialize(data: CompanyCreate, user=Depends(get_current_user)):
    if not can_initialize(user):
        raise HTTPException(403, "Owner setup unavailable")
    return new_company(data, user, initial=True)


@router.post("/add", status_code=201)
def add_company(data: CompanyCreate, user=Depends(get_current_user)):
    if not my_companies(user)["companies"]:
        raise HTTPException(403, "A company account is required")
    return new_company(data, user)


def new_company(data: CompanyCreate, user: dict, initial=False, enroll=False):
    """Provision locally or through the preconfigured first-owner setup."""
    company_id = "org_" + uuid4().hex
    # One transaction prevents a company being created without its owner.
    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")
        if initial and db.execute("SELECT 1 FROM csr_companies LIMIT 1").fetchone():
            raise HTTPException(409, "Company already configured")
        account = db.execute("SELECT role FROM support_accounts WHERE user_id=?", (user["user_id"],)).fetchone()
        if account and (enroll or account["role"] != "owner"):
            raise HTTPException(409, "This account already has a role")
        if enroll and db.execute("SELECT 1 FROM csr_memberships WHERE user_id=?", (user["user_id"],)).fetchone():
            raise HTTPException(409, "Account already configured")
        db.execute("INSERT OR IGNORE INTO support_accounts(user_id,role) VALUES(?, 'owner')", (user["user_id"],))
        db.execute("INSERT INTO tenants(id) VALUES (?)", (company_id,))
        db.execute("INSERT INTO csr_companies(id, name) VALUES (?, ?)",
                   (company_id, data.name))
        db.execute("""INSERT INTO csr_memberships(company_id, user_id, role)
                      VALUES (?, ?, 'owner')""", (company_id, user["user_id"]))
    return {"id": company_id, "name": data.name, "role": "owner"}


@router.get("")
def my_companies(user: dict = Depends(get_current_user)):
    with get_db() as db:
        rows = db.execute("""
            SELECT c.id, c.name, m.role FROM csr_companies c
            JOIN csr_memberships m ON m.company_id = c.id
            WHERE m.user_id = ? AND m.role = 'owner' ORDER BY c.name, c.id
        """, (user["user_id"],)).fetchall()
    return {"companies": [dict(row) for row in rows]}


def require_owner(company_id: str, user: dict = Depends(get_current_user)):
    with get_db() as db:
        membership = db.execute("""
            SELECT company_id FROM csr_memberships
            WHERE company_id = ? AND user_id = ? AND role = 'owner'
        """, (company_id, user["user_id"])).fetchone()
    if membership is None:
        raise HTTPException(404, "Company not found")
    return membership["company_id"]


@router.post("/{company_id}/knowledge", status_code=201)
def add_knowledge(data: DocumentCreate, tenant: str = Depends(require_owner)):
    return create_document(tenant_id=tenant, title=data.title, raw_text=data.raw_text)


@router.get("/{company_id}/knowledge")
def company_knowledge(tenant: str = Depends(require_owner)):
    docs = list_documents(tenant)
    with get_db() as db:
        counts = {r[0]: r[1] for r in db.execute(
            "SELECT document_id,count(*) FROM chunks WHERE tenant_id=? GROUP BY document_id", (tenant,))}
        states = {r[0]:r for r in db.execute("""SELECT i.* FROM csr_index_state i
            JOIN documents d ON d.id=i.document_id WHERE d.tenant_id=?""", (tenant,))}
    for doc in docs:
        state = states.get(doc["id"])
        doc["chunks"] = counts.get(doc["id"], 0)
        doc["updated"] = state["updated"] if state else doc["created_at"]
        doc["status"] = state["status"] if state else ("Indexed" if doc["chunks"] else "Draft")
    return {"count": len(docs), "documents": docs}


@router.put("/{company_id}/knowledge/{document_id}")
def edit_knowledge(document_id: str, data: DocumentCreate, tenant: str = Depends(require_owner)):
    doc = update_document(tenant, document_id, title=data.title, raw_text=data.raw_text)
    if doc is None:
        raise HTTPException(404, "Document not found")
    index_state(document_id, "Draft")
    return doc


def index_state(document_id, status):
    with get_db() as db:
        db.execute("""INSERT INTO csr_index_state(document_id,status) VALUES(?,?)
            ON CONFLICT(document_id) DO UPDATE SET status=excluded.status, updated=CURRENT_TIMESTAMP""",
                   (document_id,status))


@router.delete("/{company_id}/knowledge/{document_id}")
def remove_policy(document_id: str, tenant=Depends(require_owner)):
    if not get_document(tenant, document_id):
        raise HTTPException(404, "Document not found")
    from processing_api import processing_lock, sync_tenant_vectors
    if not processing_lock.acquire(blocking=False):
        raise HTTPException(409, "Processing busy. Please retry.")
    try:
        delete_document(tenant, document_id)
        sync_tenant_vectors(tenant)
        return {"deleted": True}
    finally:
        processing_lock.release()


@router.get("/{company_id}/knowledge/{document_id}")
def read_knowledge(document_id: str, tenant: str = Depends(require_owner)):
    doc = get_document(tenant_id=tenant, document_id=document_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    return doc


@router.post("/{company_id}/knowledge/{document_id}/process")
def process_company_document(document_id: str, tenant: str = Depends(require_owner)):
    doc = get_document(tenant_id=tenant, document_id=document_id)
    if doc is None:
        raise HTTPException(404, "Document not found")

    # Reuse the server's tokenizer and lock across personal and company jobs.
    from processing_api import processing_lock, tokenizer, sync_tenant_vectors
    from chunker import create_chunks
    from knowledge_store import save_processed_knowledge
    if not processing_lock.acquire(blocking=False):
        raise HTTPException(409, "Processing is busy. Try again shortly.")
    try:
        text = doc["raw_text"]
        # Keep the original policy wording, without extracting personal facts.
        chunks = create_chunks(text, [], tokenizer)
        if not chunks:
            raise HTTPException(422, "No indexable text.")
        save_processed_knowledge(tenant_id=tenant, document_id=document_id,
                                 source_text=text, facts=[], chunks=chunks)
        sync_tenant_vectors(tenant)
        index_state(document_id, "Indexed")
        return {"status": "indexed", "chunks_count": len(chunks)}
    except HTTPException:
        raise
    except Exception as exc:
        if get_document(tenant, document_id):
            index_state(document_id, "Failed")
        logging.getLogger(__name__).error("Company indexing failed (%s)", type(exc).__name__)
        raise HTTPException(500, "Indexing failed. Retry processing.") from exc
    finally:
        processing_lock.release()

# ==========================================
# COMPANY KNOWLEDGE SEARCH SCHEMA
# ==========================================

class PolicySearch(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )
    query: str = Field(
        min_length=1,
        max_length=500
    )

@router.post("/{company_id}/knowledge/search")
def search_company(data: PolicySearch, tenant: str = Depends(require_owner)):
    try:
        return retrieve_company(data.query, tenant=tenant)
    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Company knowledge search failed")
        raise HTTPException(500, "Company knowledge search failed.") from error


@router.post("/{company_id}/knowledge/tool")
def test_company_lookup(data: PolicySearch, tenant: str = Depends(require_owner)):
    """Admin diagnostic. Invoke the tool directly without Qwen."""
    try:
        start = time.perf_counter()
        # Bind this request's verified company before LangChain sees the query.
        search = partial(retrieve_company, tenant=tenant)
        tool = build_company_tool(search)
        message = tool.invoke({
            "type": "tool_call",
            "id": "call_" + uuid4().hex,
            "name": tool.name,
            "args": {"query": data.query},
        })
        return {
            "success": True,
            "tool": tool.name,
            "tool_call_id": message.tool_call_id,
            "model_content": json.loads(message.content),
            "qa_artifact": message.artifact,
            "llm_calls": 0,
            "total_latency_seconds": round(time.perf_counter() - start, 4),
        }
    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Company lookup tool failed")
        raise HTTPException(500, "Company lookup tool failed.") from error


@router.post("/{company_id}/knowledge/ask")
def ask_company(
    data: PolicySearch,
    tenant: str = Depends(require_owner)

):
    try:
        print("\n" + "=" * 60)
        print("COMPANY QUESTION ANSWERING")

        # ==================================
        # 1. START TOTAL TIMER
        # ==================================
        total_start = time.perf_counter()

        # ==================================
        # 2. RETRIEVE COMPANY KNOWLEDGE
        # ==================================
        retrieval_result = retrieve_company(data.query, tenant=tenant)
        print("\nRETRIEVAL SUMMARY")
        print(
            "Evidence found:",
            retrieval_result["found"]
        )
        print(
            "Decision:",
            retrieval_result["decision"]
        )
        print(
            "Accepted sources:",
            retrieval_result["source_count"]
        )

        # ==================================
        # 3. GENERATE GROUNDED RESPONSE
        # ==================================
        generation_result = generate_company_response(
            question=data.query,
            retrieval_result=retrieval_result

        )

        # ==================================
        # 4. EXTRACT GENERATION INFORMATION
        # ==================================
        answer = generation_result["answer"]
        generation_mode = (
            generation_result["generation_mode"]
        )
        llm_calls = generation_result["llm_calls"]
        generation_latency = (
            generation_result[
                "generation_latency_seconds"
            ]
        )

        # ==================================
        # 5. CALCULATE TOTAL LATENCY
        # ==================================
        total_latency = (
            time.perf_counter()
            - total_start

        )

        # ==================================
        # 6. BUILD QA ARTIFACT
        # ==================================
        qa_artifact = {
            "route": "company_grounded_qa",
            "retrieval": (
                retrieval_result["qa_artifact"]
            ),
            "generation": {
                "mode": generation_mode,
                "target_language": generation_result["target_language"],
                "metrics": generation_result.get("generation_metrics"),
                "llm_called": (
                    generation_result["llm_called"]
                ),
                "llm_calls": llm_calls,
                "evidence_count": (
                    generation_result["evidence_count"]
                )
            },
            "performance": {
                "retrieval_seconds": (
                    retrieval_result[
                        "retrieval_latency_seconds"
                    ]
                ),
                "filter_seconds": (
                    retrieval_result[
                        "filter_latency_seconds"
                    ]
                ),
                "generation_seconds": (
                    generation_latency
                ),
                "total_seconds": round(
                    total_latency,
                    4
                )
            }
        }

        # ==================================
        # 7. PRINT DIAGNOSTICS
        # ==================================
        print("\nGENERATION SUMMARY")
        print(
            "Generation mode:",
            generation_mode
        )
        print(
            "LLM calls:",
            llm_calls
        )
        print(
            "Evidence supplied:",
            generation_result["evidence_count"]
        )
        print(
            "Response characters:",
            len(answer)
        )
        print(
            "Response words:",
            len(answer.split())
        )
        print("\nPERFORMANCE SUMMARY")
        print(
            "Retrieval:",
            retrieval_result[
                "retrieval_latency_seconds"
            ],
            "seconds"
        )
        print(
            "Generation:",
            generation_latency,
            "seconds"
        )
        print(
            "Total:",
            round(total_latency, 4),
            "seconds"
        )
        print("=" * 60)

        # ==================================
        # 8. RETURN FINAL RESPONSE
        # ==================================
        return {
            "success": True,
            "route": "company_grounded_qa",
            "question": data.query,
            "answer": answer,
            "found": retrieval_result["found"],
            "generation_mode": generation_mode,
            "target_language": generation_result["target_language"],
            "generation_metrics": generation_result.get("generation_metrics"),
            "llm_calls": llm_calls,
            "source_count": (
                retrieval_result["source_count"]
            ),
            "retrieval_latency_seconds": (
                retrieval_result[
                    "retrieval_latency_seconds"
                ]
            ),
            "generation_latency_seconds": (
                generation_latency
            ),
            "total_latency_seconds": round(
                total_latency,
                4
            ),
            "qa_artifact": qa_artifact
        }
    except HTTPException:
        raise
    except Exception as error:
        logger.exception(
            "Company question answering failed"
        )
        raise HTTPException(
            status_code=500,
            detail="Company question answering failed."

        ) from error

@router.post("/{company_id}/knowledge/select")
def select_company_tool(data: PolicySearch, tenant: str = Depends(require_owner),
                        version: Literal["v1", "v2"] = "v1"):
    """Admin-only dry run. No lookup is executed."""
    from company_selector import choose_tool, choose_intent
    start = time.perf_counter()
    company_tool = build_company_tool(partial(retrieve_company, tenant=tenant))
    selector = choose_intent if version == "v2" else choose_tool
    decision = selector(data.query, company_tool)
    decision["version"] = version
    return {**decision, "llm_calls": 1, "tools_executed": 0,
            "latency_seconds": round(time.perf_counter() - start, 4)}
