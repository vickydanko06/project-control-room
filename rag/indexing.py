"""
Project Control Room - Document Indexing

Coordinates document extraction, chunking, embedding,
vector storage and SQL indexing status synchronization.
"""

import logging
from pathlib import Path

from sqlalchemy.orm import Session

from backend.models import Document, DocumentFileType, IndexingStatus

from rag.extraction import extract_text
from rag.chunking import chunk_text
from rag.vector_store import (
    store_document_chunks,
    remove_document_chunks
)


logger = logging.getLogger(__name__)


SUPPORTED_INDEXING_TYPES = {
    DocumentFileType.TXT,
    DocumentFileType.PDF,
    DocumentFileType.DOCX
}


def index_document(
    db: Session,
    document: Document,
    storage_root: Path
) -> int:
    """Index a repository document and update its indexing status."""

    document.indexing_status = IndexingStatus.PROCESSING
    db.commit()

    try:
        # Remove outdated chunks before indexing.
        remove_document_chunks(document.id)

        if document.is_archived:
            document.indexing_status = IndexingStatus.ARCHIVED
            db.commit()
            return 0

        if document.file_type not in SUPPORTED_INDEXING_TYPES:
            document.indexing_status = IndexingStatus.UNSUPPORTED
            db.commit()
            return 0

        file_path = Path(document.file_path).resolve()

        if not file_path.is_relative_to(storage_root.resolve()):
            raise ValueError("Invalid document storage path.")

        text = extract_text(file_path)
        chunks = chunk_text(text)

        if not chunks:
            raise ValueError("No extractable document text.")

        chunk_count = store_document_chunks(
            document_id=document.id,
            title=document.title,
            version=document.version,
            file_name=document.file_name,
            date_published=document.date_published,
            chunks=chunks
        )

        document.indexing_status = IndexingStatus.INDEXED
        db.commit()

        return chunk_count

    except Exception:
        db.rollback()

        logger.exception(
            "Indexing failed for document %s",
            document.id
        )

        document.indexing_status = IndexingStatus.FAILED
        db.commit()

        try:
            remove_document_chunks(document.id)
        except Exception:
            logger.exception("Unable to clean up document chunks.")

        return 0