"""
Project Control Room - Text Chunking

Splits extracted document text into overlapping chunks
for embedding and vector database indexing.
"""

from rag.config import CHUNK_SIZE, CHUNK_OVERLAP




def chunk_text(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP
) -> list[str]:
    """Split text into overlapping word-based chunks."""

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError(
            "Chunk overlap must be non-negative and smaller than chunk size."
        )

    words = text.split()
    chunks = []
    step = chunk_size - chunk_overlap

    for start in range(0, len(words), step):
        chunk_words = words[start:start + chunk_size]
        chunk = " ".join(chunk_words)
        chunks.append(chunk)

        if start + chunk_size >= len(words):
            break

    return chunks