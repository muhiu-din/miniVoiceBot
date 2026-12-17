import json

from extractor import extract_facts

from chunker import (
    segment_document,
    create_chunks,
    count_tokens,
    split_tokens
)

from knowledge_store import (
    get_document,
    save_processed_knowledge
)


MAX_FACT_EXTRACTION_DOCUMENT_TOKENS = 4096


# ============================
# REMOVE DUPLICATE FACTS
# ============================

def deduplicate_facts(facts):

    seen = set()

    unique = []


    for fact in facts:

        key = json.dumps(

            {

                "subject": fact["subject"],

                "attribute": fact["attribute"],

                "value": fact["value"]

            },

            ensure_ascii=False,

            sort_keys=True

        ).casefold()


        if key in seen:

            continue


        seen.add(key)

        unique.append(fact)


    return unique


# ============================
# DOCUMENT INGESTION
# ============================

def extract_with_fallback(segment, model, tokenizer, depth=0):
    """Retry malformed extraction on smaller pieces; raw text remains searchable."""
    try:
        return extract_facts(segment, model, tokenizer)["facts"], 0
    except ValueError:
        token_count = count_tokens(segment, tokenizer)
        if depth >= 2 or token_count <= 256:
            return [], 1

        parts = split_tokens(segment, tokenizer, max(128, token_count // 2))
        if len(parts) < 2:
            return [], 1

        facts = []
        skipped_parts = 0
        for part in parts:
            part_facts, part_skipped = extract_with_fallback(
                part, model, tokenizer, depth + 1
            )
            facts.extend(part_facts)
            skipped_parts += part_skipped
        return facts, skipped_parts

def ingest_document(

    tenant_id,

    document_id,

    model,

    tokenizer

):

    # Retrieve only the tenant's own document

    document = get_document(

        tenant_id,

        document_id
    )


    if document is None:

        raise ValueError(
            "Document not found"
        )


    raw_text = document["raw_text"]

    document_tokens = count_tokens(raw_text, tokenizer)
    extraction_mode = (
        "structured"
        if document_tokens <= MAX_FACT_EXTRACTION_DOCUMENT_TOKENS
        else "raw_text_only"
    )


    # Segment larger documents

    segments = segment_document(

        raw_text,

        tokenizer
    )


    all_facts = []
    skipped_extraction_parts = 0


    # Extract facts from each segment

    for index, segment in enumerate(

        segments if extraction_mode == "structured" else [],

        start=1

    ):

        print(

            f"Processing segment "

            f"{index}/{len(segments)}"
        )


        facts, skipped_parts = extract_with_fallback(

            segment,

            model,

            tokenizer
        )


        all_facts.extend(facts)
        skipped_extraction_parts += skipped_parts


    # Remove duplicate facts

    facts = deduplicate_facts(
        all_facts
    )


    # Create searchable chunks

    chunks = create_chunks(

        raw_text,

        facts,

        tokenizer
    )


    # Store everything securely

    result = save_processed_knowledge(

        tenant_id=tenant_id,

        document_id=document_id,

        source_text=raw_text,

        facts=facts,

        chunks=chunks
    )
    return {
        **result,
        "segments_count": len(segments),
        "skipped_extraction_parts": skipped_extraction_parts,
        "extraction_mode": extraction_mode,
    }
