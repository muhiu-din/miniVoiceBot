import re


MAX_CHUNK_TOKENS = 256

OVERLAP_TOKENS = 32

MAX_SEGMENT_TOKENS = 768


# ============================
# TOKEN COUNT
# ============================

def count_tokens(text, tokenizer):

    return len(
        tokenizer.encode(
            text,
            add_special_tokens=False
        )
    )


# ============================
# TOKEN-BASED SPLITTING
# ============================

def split_tokens(

    text,

    tokenizer,

    max_tokens,

    overlap=0

):

    if max_tokens <= 0:
        raise ValueError("Invalid token limit")

    if not 0 <= overlap < max_tokens:
        raise ValueError("Invalid overlap")


    tokens = tokenizer.encode(

        text,

        add_special_tokens=False
    )


    chunks = []

    step = max_tokens - overlap


    for start in range(0, len(tokens), step):

        end = start + max_tokens


        chunk = tokenizer.decode(

            tokens[start:end],

            skip_special_tokens=False,

            clean_up_tokenization_spaces=False
        ).strip()


        if chunk:

            chunks.append(chunk)


        if end >= len(tokens):

            break


    return chunks


# ============================
# DOCUMENT SEGMENTATION
# ============================

def segment_document(
    raw_text,
    tokenizer
):

    raw_text = raw_text.strip()


    if not raw_text:

        return []


    # Supports English and Urdu punctuation

    sentences = re.split(

        r"(?<=[.!?۔؟])\s+|\n+",

        raw_text
    )


    segments = []

    current = ""


    for sentence in sentences:

        sentence = sentence.strip()


        if not sentence:

            continue


        if count_tokens(
            sentence,
            tokenizer
        ) > MAX_SEGMENT_TOKENS:


            if current:

                segments.append(current)

                current = ""


            segments.extend(

                split_tokens(

                    sentence,

                    tokenizer,

                    MAX_SEGMENT_TOKENS
                )
            )

            continue


        candidate = (

            current + "\n" + sentence

            if current

            else sentence
        )


        if count_tokens(
            candidate,
            tokenizer
        ) > MAX_SEGMENT_TOKENS:


            if current:

                segments.append(current)


            current = sentence


        else:

            current = candidate


    if current:

        segments.append(current)


    return segments


# ============================
# CREATE RAG CHUNKS
# ============================

def create_chunks(

    raw_text,

    facts,

    tokenizer

):

    chunks = []

    seen = set()


    def add_chunk(text):

        text = text.strip()


        if not text:

            return


        normalized = " ".join(
            text.casefold().split()
        )


        if normalized in seen:

            return


        seen.add(normalized)

        chunks.append(text)


    # Structured fact chunks

    for fact in facts:

        add_chunk(fact["text"])


    # Original document chunks

    raw_chunks = split_tokens(

        raw_text,

        tokenizer,

        MAX_CHUNK_TOKENS,

        OVERLAP_TOKENS
    )


    for chunk in raw_chunks:

        add_chunk(chunk)


    return chunks