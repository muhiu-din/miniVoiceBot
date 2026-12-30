# ==========================================
# COMPANY KNOWLEDGE RELEVANCE FILTER
# ==========================================

import math


# ==========================================
# CONFIGURATION
# ==========================================

DEFAULT_SEMANTIC_THRESHOLD = 0.80


# ==========================================
# VALIDATE SEMANTIC SCORE
# ==========================================

def is_valid_score(score):

    if isinstance(score, bool):

        return False

    if not isinstance(score, (int, float)):

        return False

    if not math.isfinite(score):

        return False

    return True


# ==========================================
# FILTER RETRIEVED CHUNKS
# ==========================================

def filter_relevant_chunks(

    chunks: list,

    threshold: float = DEFAULT_SEMANTIC_THRESHOLD

) -> dict:

    # Validate threshold

    if (
        not is_valid_score(threshold)
        or not 0 <= threshold <= 1
    ):

        raise ValueError(
            "Threshold must be between 0 and 1."
        )

    # Initialize result containers

    accepted = []

    rejected = []

    # Evaluate each retrieved chunk

    for chunk in chunks:

        semantic_score = chunk.get(
            "semantic_score"
        )

        # Reject missing or invalid scores

        if not is_valid_score(semantic_score):

            rejected.append({

                "chunk_id": chunk.get("id"),

                "semantic_score": None,

                "reason": "missing_or_invalid_score"

            })

            continue

        # Accept relevant chunks

        if semantic_score >= threshold:

            accepted.append(chunk)

        # Reject irrelevant chunks

        else:

            rejected.append({

                "chunk_id": chunk.get("id"),

                "semantic_score": semantic_score,

                "reason": "below_threshold"

            })

    # Determine highest valid semantic score

    valid_scores = [

        chunk["semantic_score"]

        for chunk in chunks

        if is_valid_score(
            chunk.get("semantic_score")
        )

    ]

    best_score = max(
        valid_scores,
        default=None
    )

    # Determine final retrieval decision

    if accepted:

        decision = "relevant"

    elif not chunks:

        decision = "no_results"

    else:

        decision = "insufficient_evidence"

    # Return structured evaluation

    return {

        "found": bool(accepted),

        "decision": decision,

        "threshold": threshold,

        "best_semantic_score": best_score,

        "retrieved_count": len(chunks),

        "accepted_count": len(accepted),

        "rejected_count": len(rejected),

        "accepted": accepted,

        "rejected": rejected

    }