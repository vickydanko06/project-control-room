"""
Project Control Room - Embedding Generation

Converts document chunks and user questions into
numerical vectors for semantic search.
"""

from functools import lru_cache

from sentence_transformers import SentenceTransformer

from rag.config import EMBEDDING_MODEL, EMBEDDING_DEVICE


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    """Load and cache the embedding model."""
    return SentenceTransformer(
        EMBEDDING_MODEL,
        device=EMBEDDING_DEVICE
    )


def embed_chunks(chunks: list[str]) -> list[list[float]]:
    """Generate embeddings for document chunks."""
    if not chunks:
        return []

    model = get_embedding_model()

    embeddings = model.encode(
        chunks,
        normalize_embeddings=True
    )

    return embeddings.tolist()


def embed_query(question: str) -> list[float]:
    """Generate an embedding for a user question."""
    if not question.strip():
        raise ValueError("Question cannot be empty.")

    model = get_embedding_model()

    embedding = model.encode(
        question,
        normalize_embeddings=True
    )

    return embedding.tolist()