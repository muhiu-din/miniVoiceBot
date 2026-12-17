from functools import lru_cache
from threading import Lock

from sentence_transformers import (
    SentenceTransformer
)


MODEL_ID = "intfloat/multilingual-e5-small"

EMBEDDING_DIM = 384

DEVICE = "cpu"

BATCH_SIZE = 16


embedding_lock = Lock()


# ============================
# LOAD EMBEDDING MODEL
# ============================

@lru_cache(maxsize=1)
def load_embedding_model():

    print("Loading embedding model...")

    model = SentenceTransformer(

        MODEL_ID,

        device=DEVICE
    )

    model.max_seq_length = 512

    model.eval()

    print("Embedding model loaded")

    return model


# ============================
# EMBED DOCUMENTS
# ============================

def embed_documents(texts):

    if not texts:

        return []


    passages = [

        f"passage: {text}"

        for text in texts
    ]


    with embedding_lock:

        model = load_embedding_model()


        embeddings = model.encode(

            passages,

            batch_size=BATCH_SIZE,

            normalize_embeddings=True,

            convert_to_numpy=True,

            show_progress_bar=False
        )


    return embeddings.tolist()


# ============================
# EMBED QUERY
# ============================

def embed_query(query: str):

    if not query.strip():

        raise ValueError("Query cannot be empty")


    with embedding_lock:

        model = load_embedding_model()


        embedding = model.encode(

            f"query: {query}",

            normalize_embeddings=True,

            convert_to_numpy=True,

            show_progress_bar=False
        )


    return embedding.tolist()