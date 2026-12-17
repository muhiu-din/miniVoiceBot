import json
import re

from hybrid_retriever import hybrid_retrieve


TOP_K = 5

MAX_CONTEXT_CHARS = 4000


PERSONAL_PATTERNS = [

    # English personal questions

    r"\bwhat (is|are) my\b",

    r"\bwhat do i\b",

    r"\bwhere (do|did) i\b",

    r"\bwhere am i from\b",

    r"\bwho am i\b",

    r"\bwhat am i\b",

    r"\bdo you know my\b",

    r"\btell me about myself\b",

    r"\bwhat do you know about me\b",

    r"\bwhat is my background\b",

    r"\bmy (name|age|skills|education|job|profession|experience|university|address|projects|preferences)\b",


    # Urdu personal questions

    r"(میرا|میری|میرے).*(کیا|کون|کہاں|کتنا|کتنی)",

    r"(کیا|کون|کہاں).*(میرا|میری|میرے)",

    r"میں کہاں",

    r"میں کون ہوں",

    r"میں کیا کام",

    r"میں کیا پڑھ",

    r"میں کہاں رہ",

    r"میں کہاں پڑھ",

    r"میرے بارے میں",

    r"میری مہارت",

    r"میری تعلیم",

    r"میرا نام"
]


def requires_personal_knowledge(query: str):

    query = query.casefold().strip()

    return any(

        re.search(pattern, query)

        for pattern in PERSONAL_PATTERNS
    )


# ============================
# RETRIEVE PERSONAL KNOWLEDGE
# ============================

def build_rag_context(
    tenant_id: str | None,
    query: str
):

    if not tenant_id:

        return {
            "mode": "general",
            "context": "[]",
            "sources": []
        }


    if not requires_personal_knowledge(query):

        return {
            "mode": "general",
            "context": "[]",
            "sources": []
        }


    results = hybrid_retrieve(

        tenant_id=tenant_id,

        query=query,

        top_k=TOP_K
    )


    if not results:

        return {
            "mode": "personal",
            "context": "[]",
            "sources": []
        }


    passages = []

    sources = []


    for result in results:

        passage = {

            "source": len(passages) + 1,

            "content": result["content"]
        }


        candidate = passages + [passage]


        serialized = json.dumps(

            candidate,

            ensure_ascii=False
        )


        if len(serialized) > MAX_CONTEXT_CHARS:

            continue


        passages.append(passage)


        sources.append({

            "chunk_id": result["id"],

            "document_id": result["document_id"],

            "rrf_score": result["rrf_score"],

            "bm25_score": result.get(
                "bm25_score"
            ),

            "semantic_score": result.get(
                "semantic_score"
            )
        })


    return {

        "mode": "personal",

        "context": json.dumps(

            passages,

            ensure_ascii=False
        ),

        "sources": sources
    }
