"""
Project Control Room - Document Retrieval

Retrieves relevant document chunks and validates
their eligibility against the SQL database.
"""

from sqlalchemy.orm import Session

from backend.models import Document, IndexingStatus
from rag.config import MAX_RESULTS, MAX_DISTANCE
from rag.embeddings import embed_query
from rag.vector_store import get_collection


def retrieve_chunks(
    db: Session,
    question: str,
    max_results: int = MAX_RESULTS,
    max_distance: float = MAX_DISTANCE,
) -> list[dict]:
    """Retrieve relevant, active, and current document chunks."""

    if not question.strip():
        raise ValueError("Question cannot be empty.")

    if max_results <= 0:
        raise ValueError("Maximum results must be positive.")

    collection = get_collection()
    total_chunks = collection.count()

    if total_chunks == 0:
        return []

    query_embedding = embed_query(question)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(max_results * 3, total_chunks),
        include=["documents", "metadatas", "distances"],
    )

    retrieved_chunks = []

    for text, metadata, distance in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        if distance > max_distance:
            continue

        document = db.get(
            Document, metadata["document_id"]
        )

        if document is None:
            continue

        if document.is_archived:
            continue

        if document.indexing_status != IndexingStatus.INDEXED:
            continue

        if document.version != metadata["version"]:
            continue

        if document.title != metadata["title"]:
            continue

        if document.file_name != metadata["file_name"]:
            continue

        if document.date_published.isoformat() != metadata["date_published"]:
            continue

        retrieved_chunks.append({
            "document_id": document.id,
            "title": document.title,
            "version": document.version,
            "file_name": document.file_name,
            "date_published": document.date_published.isoformat(),
            "chunk_index": metadata["chunk_index"],
            "text": text,
            "distance": float(distance),
        })

        if len(retrieved_chunks) >= max_results:
            break

    return retrieved_chunks