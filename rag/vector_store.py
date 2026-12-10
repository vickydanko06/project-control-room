"""
Project Control Room - Vector Store

Manages persistent ChromaDB storage for document
chunks, embeddings and source metadata.
"""

from functools import lru_cache

import chromadb

from datetime import datetime

from rag.config import CHROMA_PATH, CHROMA_COLLECTION
from rag.embeddings import embed_chunks


@lru_cache(maxsize=1)
def get_chroma_client():
    """Initialize and reuse the persistent ChromaDB client."""
    return chromadb.PersistentClient(path=CHROMA_PATH)


def get_collection():
    """Retrieve or create the document collection."""
    client = get_chroma_client()

    return client.get_or_create_collection(
        name=CHROMA_COLLECTION,
        configuration={"hnsw": {"space": "cosine"}},
        embedding_function=None
    )

def store_document_chunks(
    document_id: int,
    title: str,
    version: str,
    file_name: str,
    date_published: datetime,
    chunks: list[str]
) -> int:
    """Store document chunks, embeddings and source metadata."""

    if not chunks:
        raise ValueError("No document chunks available for indexing.")

    collection = get_collection()
    embeddings = embed_chunks(chunks)

    ids = []
    metadatas = []

    for index, chunk in enumerate(chunks):
        chunk_id = f"{document_id}_v{version}_{index}"

        ids.append(chunk_id)

        metadatas.append({
            "document_id": document_id,
            "title": title,
            "version": version,
            "file_name": file_name,
            "date_published": date_published.isoformat(),
            "chunk_index": index
        })

    collection.upsert(
        ids=ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return len(chunks)

def remove_document_chunks(document_id: int) -> None:
    """Remove all indexed chunks associated with a document."""

    collection = get_collection()

    collection.delete(
        where={"document_id": document_id}
    )