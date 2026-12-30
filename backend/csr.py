"""Company-scoped agent shared by authenticated text and voice sessions."""
import json
from typing import Literal
import re
from functools import partial
from time import perf_counter
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict, Field

from auth import get_current_user
from company_api import require_owner, my_companies, can_initialize, CompanyCreate, new_company
from company_generator import generate_company_response
from company_retrieval import retrieve_company
from company_selector import Order, Ticket, choose_intent
from company_tool import build_company_tool
from database import get_db
from csr_language import detect_csr_language
from ticket_workflow import ticket_action, draft
from service_checks import digits, order_request, missing_payment, evaluate
from speech_text import normalize_refs
from return_policy import BYPASS, THANKS, DELIVERY, PURCHASE, RETURN, AGE, delivery_answer
from ticket_workflow import YES

router = APIRouter(prefix="/companies/{company_id}/desk")
portal = APIRouter(prefix="/support")


def init_desk():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS support_settings(
          id INTEGER PRIMARY KEY CHECK(id=1), company TEXT REFERENCES csr_companies(id));
        CREATE TABLE IF NOT EXISTS support_customers(
          company TEXT REFERENCES csr_companies(id), user_id TEXT NOT NULL, code TEXT UNIQUE NOT NULL,
          PRIMARY KEY(company,user_id));
        CREATE TABLE IF NOT EXISTS support_channels(
          provider TEXT PRIMARY KEY, company TEXT UNIQUE REFERENCES csr_companies(id));
        INSERT OR IGNORE INTO support_accounts(user_id,role)
          SELECT user_id,'owner' FROM csr_memberships WHERE role='owner';
        INSERT OR IGNORE INTO support_channels(provider,company)
          SELECT user_id,s.company FROM support_settings s JOIN csr_memberships m
          ON m.company_id=s.company WHERE m.role='owner';
        INSERT OR IGNORE INTO support_accounts(user_id,role,provider)
          SELECT sc.user_id,'customer',min(m.user_id) FROM support_customers sc
          JOIN csr_memberships m ON m.company_id=sc.company AND m.role='owner' GROUP BY sc.user_id;
        CREATE TABLE IF NOT EXISTS desk_records(
          company TEXT REFERENCES csr_companies(id), ref TEXT, status TEXT, detail TEXT,
          PRIMARY KEY(company,ref));
        CREATE TABLE IF NOT EXISTS desk_calls(
          id TEXT PRIMARY KEY, company TEXT REFERENCES csr_companies(id),
          operator TEXT, channel TEXT, memory TEXT DEFAULT '{}', revision INTEGER DEFAULT 0);
        CREATE INDEX IF NOT EXISTS desk_company ON desk_calls(company);
        CREATE TABLE IF NOT EXISTS desk_turns(
          call_id TEXT REFERENCES desk_calls(id), seq INTEGER, question TEXT, answer TEXT,
          route TEXT, outcome TEXT, evidence TEXT, ms INTEGER, score INTEGER,
          created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(call_id,seq));
        """)
        additions = {
            "desk_records": {"customer": "TEXT REFERENCES support_customers(code)",
                             "created": "TEXT", "origin": "TEXT REFERENCES desk_calls(id)"},
            "desk_turns": {"language": "TEXT", "mode": "TEXT", "review_score": "INTEGER", "flags": "TEXT", "qa_version": "INTEGER"},
        }
        for table, columns in additions.items():
            existing = {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}
            for column, sql_type in columns.items():
                if column not in existing:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}")
        for row in db.execute("SELECT * FROM desk_turns WHERE review_score IS NULL OR qa_version IS NULL OR qa_version<2").fetchall():
            score, flags = check_turn(db, row["call_id"], row["seq"], dict(row))
            db.execute("UPDATE desk_turns SET review_score=?,flags=?,qa_version=2 WHERE call_id=? AND seq=?",
                       (score, json.dumps(flags), row["call_id"], row["seq"]))


def check_turn(db, call_id, seq, turn):
    previous = db.execute("SELECT route,outcome,question FROM desk_turns WHERE call_id=? AND seq=?",
                          (call_id,seq-1)).fetchone()
    if isinstance(turn["evidence"], str):
        turn["evidence"] = json.loads(turn["evidence"])
    return evaluate(turn, previous)


class Enrollment(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    role: Literal["company", "customer"]
    name: str | None = Field(default=None, min_length=1, max_length=120)


@portal.post("/account", status_code=201)
def enroll(data: Enrollment, user=Depends(get_current_user)):
    if data.role == "company":
        if not data.name:
            raise HTTPException(422, "Enter your company name")
        return new_company(CompanyCreate(name=data.name), user, enroll=True)
    with get_db() as db:
        if not db.execute("INSERT OR IGNORE INTO support_accounts(user_id,role) VALUES(?,'customer')",
                          (user["user_id"],)).rowcount:
            raise HTTPException(409, "This account already has a role")
    return {"role":"customer"}


@portal.put("/destination/{company}")
def choose_provider(company: str, user=Depends(get_current_user)):
    with get_db() as db:
        if not db.execute("""UPDATE support_accounts SET provider=(
                SELECT provider FROM support_channels WHERE company=?)
                WHERE user_id=? AND role='customer'
                AND EXISTS(SELECT 1 FROM support_channels WHERE company=?)""",
                (company,user["user_id"],company)).rowcount:
            raise HTTPException(403, "Customer account and live company required")
    return {"company":company}


@portal.get("")
def access(user=Depends(get_current_user)):
    uid = user["user_id"]
    with get_db() as db:
        account = db.execute("SELECT role,provider FROM support_accounts WHERE user_id=?", (uid,)).fetchone()
        if not account:
            return {"role": "setup" if can_initialize(user) else "choose"}
        if account["role"] == "owner":
            owned = my_companies(user)["companies"]
            channel = db.execute("SELECT company FROM support_channels WHERE provider=?", (uid,)).fetchone()
            return {"role":"owner", "companies":owned, "active":channel[0] if channel else None}
        available = db.execute("""SELECT c.id,c.name,s.provider FROM support_channels s
            JOIN csr_companies c ON c.id=s.company ORDER BY c.name,c.id""").fetchall()
        options = [{"id":r["id"],"name":r["name"]} for r in available]
        current = next((r for r in available if r["provider"] == account["provider"]), None)
        if not current:
            return {"role":"customer", "company":None, "options":options}
        key = (current["id"], user["user_id"])
        sql = "SELECT code FROM support_customers WHERE company=? AND user_id=?"
        existing = db.execute(sql, key).fetchone()
        if not existing:
            db.execute("""INSERT INTO support_customers(company,user_id,code) VALUES(?,?,?)
                          ON CONFLICT(company,user_id) DO NOTHING""",
                       (*key, "C-" + uuid4().hex[:12].upper()))
            existing = db.execute(sql, key).fetchone()
        code = existing["code"]
        return {"role": "customer", "company": {"id":current["id"], "name":current["name"]}, "code": code, "options":options}


@router.put("/activate")
def activate(company=Depends(require_owner), user=Depends(get_current_user)):
    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""INSERT INTO support_channels(provider,company) VALUES(?,?)
                      ON CONFLICT(provider) DO UPDATE SET company=excluded.company""", (user["user_id"],company))
    return {"active": company}


@router.delete("/activate")
def disconnect(company=Depends(require_owner)):
    with get_db() as db:
        db.execute("UPDATE support_channels SET company=NULL WHERE company=?", (company,))
    return {"active": None}


def authorize_support(company, user):
    if not company:
        raise HTTPException(403, "Support company required")
    profile = access(user)
    if profile["role"] == "owner":
        require_owner(company, user)
        return None
    if not profile.get("company") or profile["company"]["id"] != company:
        raise HTTPException(403, "Support unavailable")
    return profile["code"]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    ref: str = Field(pattern=r"^([0-9]{1,32}|TKT-[A-Z0-9]{1,32})$")
    status: str = Field(min_length=1, max_length=80)
    detail: str = Field(default="", max_length=500)
    customer: str | None = Field(default=None, pattern=r"^C-[A-F0-9]{12}$")


@router.put("/records")
def save_record(data: Record, company=Depends(require_owner)):
    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")
        if data.customer and not db.execute(
            "SELECT 1 FROM support_customers WHERE company=? AND code=?", (company, data.customer)
        ).fetchone():
            raise HTTPException(422, "Unknown customer code for this company")
        existing = db.execute("SELECT customer FROM desk_records WHERE company=? AND ref=?",
                              (company, data.ref)).fetchone()
        if existing and existing["customer"] and existing["customer"] != data.customer:
            raise HTTPException(409, "This reference already belongs to a customer. Select it to edit.")
        db.execute("""INSERT INTO desk_records(company,ref,status,detail,customer,created) VALUES(?,?,?,?,?,CURRENT_TIMESTAMP)
            ON CONFLICT(company,ref) DO UPDATE SET status=excluded.status,
            detail=excluded.detail,customer=excluded.customer""",
                   (company, data.ref, data.status, data.detail, data.customer))
    return data


@router.get("")
def dashboard(company=Depends(require_owner)):
    with get_db() as db:
        records = db.execute("SELECT ref,status,detail,customer,created,origin FROM desk_records WHERE company=? ORDER BY ref",
                             (company,)).fetchall()
        source = " FROM desk_turns t JOIN desk_calls c ON c.id=t.call_id WHERE company=? "
        metrics = db.execute("""SELECT count(distinct call_id) calls,count(*) turns,
            round(avg(review_score)) qa,round(avg(ms)) latency,
            count(*) FILTER(WHERE outcome='fallback') fallbacks""" + source, (company,)).fetchone()
        calls = db.execute("""SELECT call_id,channel,(SELECT code FROM support_customers sc
            WHERE sc.company=c.company AND sc.user_id=c.operator) customer,min(created) started,max(created) updated,count(*) turns,
            sum(ms) total_ms,sum(review_score) points,sum(flags!='[]') flagged,round(avg(ms)) latency,
            sum(outcome='fallback') fallbacks,sum(outcome='clarify') clarifications,
            sum(ms>3000) slow,group_concat(distinct language) languages,
            (SELECT outcome FROM desk_turns WHERE call_id=c.id ORDER BY seq DESC LIMIT 1) outcome,
            round(avg(review_score)) qa""" + source + "GROUP BY call_id ORDER BY max(t.rowid) DESC",
                           (company,)).fetchall()
    return {"records": list(map(dict, records)), "calls": list(map(dict, calls)), "metrics": dict(metrics)}


@router.get("/calls/{call_id}")
def transcript(call_id: str, company=Depends(require_owner)):
    with get_db() as db:
        rows = [dict(row) for row in db.execute("""SELECT t.* FROM desk_turns t
            JOIN desk_calls c ON c.id=t.call_id WHERE company=? AND call_id=? ORDER BY seq""",
                                                (company, call_id))]
        for turn in rows:
            turn["score"] = turn.pop("review_score")
            turn["flags"] = json.loads(turn["flags"])
            turn["sources"] = []
            for chunk in json.loads(turn["evidence"]):
                source = db.execute("""SELECT d.title,k.content FROM chunks k JOIN documents d
                    ON k.document_id=d.id AND k.tenant_id=d.tenant_id
                    WHERE k.tenant_id=? AND k.id=?""", (company, chunk)).fetchone()
                if source:
                    turn["sources"].append(dict(source))
        return rows


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=500)
    call_id: str | None = Field(default=None, pattern="^[a-f0-9]{32}$")


@router.post("/turn")
def text_turn(data: Message, company=Depends(require_owner), user=Depends(get_current_user)):
    return respond(company, user["user_id"], data.call_id, data.query)


class CustomerMessage(Message):
    company: str = Field(pattern=r"^org_[a-f0-9]{32}$")


@portal.post("/turn")
def customer_turn(data: CustomerMessage, user=Depends(get_current_user)):
    code = authorize_support(data.company, user)
    if not code:
        raise HTTPException(403, "Use the owner workspace")
    result = respond(data.company, user["user_id"], data.call_id, data.query, customer=code)
    return {key: result[key] for key in ("call_id", "answer", "pending", "created")}


@portal.post("/{company}/conversations")
def start_call(company: str, user=Depends(get_current_user)):
    if not authorize_support(company, user):
        raise HTTPException(403, "Customer access required")
    call_id = uuid4().hex
    with get_db() as db:
        db.execute("INSERT INTO desk_calls(id,company,operator,channel) VALUES(?,?,?,?)",
                   (call_id, company, user["user_id"], "voice"))
    return {"call_id": call_id}


def own_call(company, operator, call_id):
    with get_db() as db:
        if not db.execute("SELECT 1 FROM desk_calls WHERE id=? AND company=? AND operator=?",
                          (call_id, company, operator)).fetchone():
            raise HTTPException(404, "Conversation not found")


@portal.get("/{company}/conversations")
def history(company: str, user=Depends(get_current_user)):
    if not authorize_support(company, user):
        raise HTTPException(403, "Customer access required")
    with get_db() as db:
        return [dict(r) for r in db.execute("""SELECT c.id,t.created,t.question FROM desk_calls c
            JOIN desk_turns t ON t.call_id=c.id AND t.seq=c.revision
            WHERE c.operator=? AND c.company=? ORDER BY t.rowid DESC""", (user["user_id"],company))]


@portal.get("/{company}/conversations/{call_id}")
def own_messages(company: str, call_id: str, user=Depends(get_current_user)):
    if not authorize_support(company, user):
        raise HTTPException(403, "Customer access required")
    own_call(company, user["user_id"], call_id)
    with get_db() as db:
        return [dict(r) for r in db.execute(
            """SELECT t.question,t.answer,t.created,
               CASE WHEN t.seq=c.revision THEN json_extract(c.memory,'$.pending') END pending
               FROM desk_turns t JOIN desk_calls c ON t.call_id=c.id WHERE call_id=? ORDER BY seq""", (call_id,))]


def lookup_tools(company, customer):
    def lookup(ref):
        with get_db() as db:
            row = db.execute("SELECT status,detail FROM desk_records WHERE company=? AND ref=? "
                             "AND (? IS NULL OR customer=?)", (company, ref, customer, customer)).fetchone()
        return dict(row) if row else None

    @tool(args_schema=Order)
    def get_order_status(order_id: str):
        """Check one company order."""
        return lookup(order_id)

    @tool(args_schema=Ticket)
    def get_ticket_status(ticket_id: str):
        """Check one company support ticket."""
        return lookup(ticket_id)

    return {t.name: t for t in (get_order_status, get_ticket_status)}


def decide(company, question, state, customer):
    """Prepare a reply. Defer writes until the call revision is checked."""
    phrase = question.casefold().strip(" .!?۔؟")
    pending = state.get("pending", "")
    if BYPASS.search(question) or BYPASS.search(pending):
        for key in ("offer", "pending", "describe", "awaiting", "delivery_question"):
            state.pop(key, None)
        state["blocked_override"] = True
        return "policy_boundary", "answered", (
            "I can't bypass company policy or approve a return. No ticket was created. "
            "To request a staff review, tell me your order number and what happened."), []
    if state.get("blocked_override"):
        if phrase in YES:
            return "policy_boundary", "clarify", "No ticket was created. Please describe the issue and give your order number for a staff review.", []
        state.pop("blocked_override")
        if re.search(r"\border\s*(?:number|id)?\s*#?\s*\d{1,32}\b", phrase) and len(phrase.split()) >= 4 and not phrase.startswith(("check","track","where")):
            return draft(state, ("Staff review requested. No exception approved. " + question)[:500])
    if THANKS.fullmatch(question.strip()) and not pending:
        return "thanks", "answered", "You're welcome! I'm here if you need anything else.", []
    phrase = re.sub(r"\b(?:ticlet|tiket|tickett|ticekt|tickt)(s?)\b", r"ticket\1", phrase)
    phrase = re.sub(r"^(?:could|can|would) (?:u|you) (?:please )?", "", phrase)
    followup = bool(state.pop("delivery_question", False) and (DELIVERY.search(question) or AGE.search(question) or phrase in ("yesterday","today")))
    timed_return = followup or (RETURN.search(question) and (PURCHASE.search(question) or DELIVERY.search(question)))
    if not state.get("pending") and missing_payment(question):
        previous = re.fullmatch(r"Status of order ([0-9]{1,32})", state.get("last",""))
        if previous and not re.search(r"\d", question):
            ref = previous[1]
            record = lookup_tools(company, customer)["get_order_status"].invoke({"order_id":ref})
            if record:
                issue = f"Order {ref}: customer reports a missing payment. {question}"[:500]
                draft(state, issue)
                return "payment_dispute", "clarify", (
                    f"I'm sorry the payment hasn't reached you. Order {ref} is marked {record['status']}. "
                    "I can't verify a bank deposit. Should I open a ticket asking the team to trace "
                    f"the payment for order {ref}? Say yes or no."), []
    action = ticket_action(question, state)
    if action:
        return action

    # Resolve a customer's own cases without requiring them to remember a long ID.
    question_ref = None
    if customer and re.fullmatch(
        r"(?:(?:show|list|check|track|what is|what's|where is|can you check|i want to check|i want) )?"
        r"(?:me )?(?:the status of )?my (?:latest |last |open )?(?:tickets?|complaints?)(?: status)?",
        phrase
    ):
        with get_db() as db:
            cases = db.execute("""SELECT ref,status FROM desk_records
                WHERE company=? AND customer=? AND ref LIKE 'TKT-%'
                AND (?=0 OR lower(trim(status)) NOT IN ('resolved','closed','cancelled','canceled'))
                ORDER BY rowid DESC LIMIT 3""", (company, customer, int("open" in phrase))).fetchall()
        if not cases:
            if "open" in phrase:
                return "list_tickets", "answered", "You have no open tickets here.", []
            return "list_tickets", "answered", "You have no tickets here yet. Tell me what happened and ask me to open a ticket.", []
        recent = re.fullmatch(r"Status of ticket (TKT-[A-Za-z0-9]+)", state.get("last", ""))
        if recent and re.search(r"\b(ticket|complaint)\b", phrase) and "open" not in phrase and "latest" not in phrase:
            question_ref = recent[1]
        elif len(cases) == 1 or "latest" in phrase or "last" in phrase:
            question_ref = cases[0]["ref"]
        else:
            summary = ", ".join(f"{r['ref']} ({r['status']})" for r in cases)
            return "list_tickets", "answered", f"Your recent tickets are {summary}. Give me a reference for details.", []

    policy = build_company_tool(partial(retrieve_company, tenant=company))
    query = question_ref or normalize_refs(question)
    order = order_request(question)
    supplied = digits(phrase)
    if supplied and state.get("awaiting"):
        if state["awaiting"] == "order":
            order = supplied
        else:
            query = "ticket TKT-" + supplied
    elif not question_ref and phrase in {"status", "check again", "what about it", "any update", "and now"} and state.get("last"):
        query = state["last"]
    query = re.sub(r"\b(?:ticket|tkt)\s+(?:number\s+)?([0-9]+)\b", r"ticket TKT-\1", query, flags=re.I)
    if len(query) > 500:
        query = question
    matched = re.fullmatch(r"(?:status of )?(?:ticket )?(TKT-[A-Za-z0-9]{1,32})[.?!]?", query, re.I)
    spoken_ref = re.fullmatch(r"(?:please )?(?:check |track |what is the status of |status of |show )?(?:my )?ticket (TKT-[0-9]{1,32})(?: status)?[.?!]?", query, re.I)
    if spoken_ref:
        matched = spoken_ref
    if timed_return:
        choice = {"tool":policy.name, "args":{"query":"What is the return policy?"}}
    elif order is not None:
        choice = ({"tool":"get_order_status", "args":{"order_id":order}} if order else
                  {"tool":None, "decision":"missing_order_id"})
    elif matched:
        choice = {"tool": "get_ticket_status", "args": {"ticket_id": matched[1].upper()}}
    else:
        choice = choose_intent(query, policy)
    route = choice["tool"] or choice["decision"]
    state.pop("awaiting", None)
    if route.startswith("missing_"):
        kind = route.split("_")[1]
        state.pop("last", None)
        state["awaiting"] = kind
        example = "order 1002" if kind == "order" else "ticket TKT-1001"
        return route, "clarify", f"Please give one {kind} ID, for example {example}.", []
    if route == policy.name:
        result = policy.invoke({"type": "tool_call", "id": uuid4().hex,
                                "name": route, "args": choice["args"]})
        content = json.loads(result.content)
        if timed_return:
            answer = delivery_answer(question, content["passages"], followup)
            if not answer:
                return route, "fallback", "I couldn't verify the return window for this item. Please ask for a staff review.", result.artifact["sent_chunk_ids"]
            if answer.endswith("?"):
                state["delivery_question"] = True
            return route, "clarify" if answer.endswith("?") else "answered", answer, result.artifact["sent_chunk_ids"]
        content["passages"] = [{"content": p} for p in content["passages"]]
        reply = generate_company_response(query, content)
        ok = reply["generation_mode"] == "grounded_generation"
        return route, "answered" if ok else "fallback", reply["answer"], result.artifact["sent_chunk_ids"]
    if choice["tool"]:
        record = lookup_tools(company, customer)[route].invoke(choice["args"])
        ref = next(iter(choice["args"].values()))
        if not record:
            state.pop("last", None)
            state["awaiting"] = "order" if route == "get_order_status" else "ticket"
            return route, "fallback", f"I couldn't find {ref}. Please check the ID.", []
        state["last"] = "Status of " + ("ticket " if ref.startswith("TKT-") else "order ") + ref
        if route == "get_ticket_status":
            status = record["status"].strip()
            if status.casefold() == "refunded processed":
                status = "Refund processed"
            return route, "answered", f"Ticket {ref}. Status: {status}. Issue: {record['detail']}".strip(), []
        return route, "answered", f"{ref} is {record['status']}. {record['detail']}".strip(), []
    if route == "greeting":
        return route, "answered", "Hello! How can I help with your order or a company policy?", []
    return route, "fallback", "I can check orders, tickets and policies or file a complaint.", []


def respond(company, operator, call_id, query, channel="text", cancel=None, customer=None):
    started = perf_counter()
    with get_db() as db:
        row = db.execute("""SELECT memory,revision FROM desk_calls
            WHERE id=? AND company=? AND operator=? AND (channel=? OR ? IS NOT NULL)""",
                         (call_id, company, operator, channel, customer)).fetchone()
    if call_id and not row:
        raise HTTPException(404, "Call not found")
    state, rev = (json.loads(row["memory"]), row["revision"]) if row else ({}, 0)
    route, outcome, answer, evidence = decide(company, query, state, customer)
    with get_db() as db:
        db.execute("BEGIN IMMEDIATE")
        if customer and not db.execute("""SELECT 1 FROM support_customers sc
            JOIN support_channels s ON s.company=sc.company
            JOIN support_accounts a ON a.user_id=sc.user_id AND a.provider=s.provider
            WHERE sc.company=? AND sc.user_id=? AND sc.code=?""", (company, operator, customer)).fetchone():
            raise HTTPException(409, "The support company changed. Refresh to reconnect.")
        if cancel and cancel.is_set():
            return None
        if not call_id:
            call_id = uuid4().hex
            db.execute("INSERT INTO desk_calls(id,company,operator,channel) VALUES(?,?,?,?)",
                       (call_id, company, operator, channel))
        if route == "create_ticket":
            @tool
            def create_ticket(issue: str) -> str:
                """File a confirmed complaint in the current transaction."""
                ref = "TKT-" + str(uuid4().int % 10**10).zfill(10)
                db.execute("""INSERT INTO desk_records(company,ref,status,detail,customer,created,origin)
                               VALUES(?,?,?,?,?,CURRENT_TIMESTAMP,?)""", (company, ref, "Open", issue, customer, call_id))
                return ref

            ticket = create_ticket.invoke({"issue": state.pop("pending")})
            state["last"] = "Status of ticket " + ticket
            answer = f"Your ticket {ticket} is open for review. For updates, ask 'Can you check my ticket status?'."
        if not db.execute("""UPDATE desk_calls SET memory=?,revision=revision+1,
            channel=CASE WHEN revision=0 THEN ? WHEN channel=? THEN channel ELSE 'mixed' END
            WHERE id=? AND revision=?""", (json.dumps(state), channel, channel, call_id, rev)).rowcount:
            raise HTTPException(409, "Call changed. Review the latest reply.")
        ms = round((perf_counter() - started) * 1000)
        score, flags = check_turn(db, call_id, rev+1, {
            "question":query, "answer":answer, "route":route, "outcome":outcome,
            "ms":ms, "evidence":evidence})
        db.execute("""INSERT INTO desk_turns(call_id,seq,question,answer,route,outcome,evidence,ms,score,language,mode,review_score,flags,qa_version)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,2)""",
                   (call_id, rev+1, query, answer, route, outcome, json.dumps(evidence), ms, score,
                    detect_csr_language(query), channel, score, json.dumps(flags)))
        created = db.execute("SELECT created FROM desk_turns WHERE call_id=? AND seq=?",
                             (call_id, rev+1)).fetchone()[0]
    return {"call_id": call_id, "answer": answer, "score": score, "route": route,
            "pending": state.get("pending"), "created": created}
