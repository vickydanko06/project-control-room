"""
Project Control Room - Retrieval Testing

Tests document eligibility, relevance filtering,
version control and retrieval limits.
"""

import pytest

from datetime import datetime
from unittest.mock import Mock

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, enable_foreign_keys
from backend.models import (
    User,
    UserRole,
    Document,
    DocumentFileType,
    IndexingStatus
)

import rag.retrieval as retrieval_module


@pytest.fixture
def db_session():
    """Provide an isolated database session."""

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    event.listen(engine, "connect", enable_foreign_keys)
    Base.metadata.create_all(engine)

    db = sessionmaker(bind=engine)()

    try:
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture
def indexed_document(db_session):
    """Create an active, indexed repository document."""

    user = User(
        first_name="Test",
        last_name="Admin",
        email="retrieval@example.com",
        password_hash="test-only",
        role=UserRole.ADMIN,
        is_active=True
    )

    db_session.add(user)
    db_session.commit()

    document = Document(
        title="Internal Audit Policy",
        file_name="audit_policy.txt",
        file_path="audit_policy.txt",
        version="2",
        file_type=DocumentFileType.TXT,
        date_published=datetime(2026, 12, 10),
        uploaded_by_id=user.id,
        indexing_status=IndexingStatus.INDEXED,
        is_archived=False
    )

    db_session.add(document)
    db_session.commit()
    db_session.refresh(document)

    return document


@pytest.fixture
def vector_metadata(indexed_document):
    """Provide matching vector metadata."""

    return {
        "document_id": indexed_document.id,
        "title": indexed_document.title,
        "version": indexed_document.version,
        "file_name": indexed_document.file_name,
        "date_published": indexed_document.date_published.isoformat(),
        "chunk_index": 0
    }


def mock_vector_results(
    monkeypatch, metadata, distances
):
    """Replace live vector search with controlled results."""

    collection = Mock()
    collection.count.return_value = len(metadata)

    collection.query.return_value = {
        "documents": [
            ["Critical audit findings are due within 15 days."]
            * len(metadata)
        ],
        "metadatas": [metadata],
        "distances": [distances]
    }

    monkeypatch.setattr(
        retrieval_module,
        "get_collection",
        lambda: collection
    )

    monkeypatch.setattr(
        retrieval_module,
        "embed_query",
        Mock(return_value=[0.1] * 384)
    )

    return collection

def test_retrieve_active_document(
    db_session, monkeypatch, vector_metadata
):
    """Include relevant, current, indexed documents."""

    mock_vector_results(
        monkeypatch, [vector_metadata], [0.39]
    )

    results = retrieval_module.retrieve_chunks(
        db_session, "What is the audit deadline?"
    )

    assert len(results) == 1
    assert results[0]["version"] == "2"
    assert results[0]["document_id"] == vector_metadata["document_id"]
    assert results[0]["distance"] == 0.39


@pytest.mark.parametrize(
    "field,value",
    [
        ("is_archived", True),
        ("indexing_status", IndexingStatus.PENDING),
        ("indexing_status", IndexingStatus.PROCESSING),
        ("indexing_status", IndexingStatus.FAILED),
        ("indexing_status", IndexingStatus.UNSUPPORTED),
        ("indexing_status", IndexingStatus.ARCHIVED)
    ]
)
def test_retrieve_ineligible_document(
    db_session, monkeypatch, indexed_document,
    vector_metadata, field, value
):
    """Exclude archived and non-indexed documents."""

    setattr(indexed_document, field, value)
    db_session.commit()

    mock_vector_results(
        monkeypatch, [vector_metadata], [0.39]
    )

    results = retrieval_module.retrieve_chunks(
        db_session, "What is the audit deadline?"
    )

    assert results == []


@pytest.mark.parametrize(
    "field,value",
    [
        ("version", "1"),
        ("title", "Old Audit Policy"),
        ("file_name", "old_policy.txt"),
        ("date_published", "2025-01-01T00:00:00")
    ]
)
def test_retrieve_stale_metadata(
    db_session, monkeypatch, vector_metadata,
    field, value
):
    """Exclude outdated vector metadata."""

    vector_metadata[field] = value

    mock_vector_results(
        monkeypatch, [vector_metadata], [0.39]
    )

    results = retrieval_module.retrieve_chunks(
        db_session, "What is the audit deadline?"
    )

    assert results == []


def test_retrieve_deleted_document(
    db_session, monkeypatch,
    indexed_document, vector_metadata
):
    """Exclude orphaned vectors for deleted documents."""

    db_session.delete(indexed_document)
    db_session.commit()

    mock_vector_results(
        monkeypatch, [vector_metadata], [0.39]
    )

    results = retrieval_module.retrieve_chunks(
        db_session, "What is the audit deadline?"
    )

    assert results == []


def test_retrieve_irrelevant_document(
    db_session, monkeypatch, vector_metadata
):
    """Exclude chunks exceeding the distance threshold."""

    mock_vector_results(
        monkeypatch, [vector_metadata], [0.95]
    )

    results = retrieval_module.retrieve_chunks(
        db_session,
        "How do I bake a cake?",
        max_distance=0.8
    )

    assert results == []


def test_retrieve_empty_repository(
    db_session, monkeypatch
):
    """Avoid embedding and searching an empty repository."""

    collection = mock_vector_results(
        monkeypatch, [], []
    )

    results = retrieval_module.retrieve_chunks(
        db_session, "What is the audit deadline?"
    )

    assert results == []

    collection.query.assert_not_called()
    retrieval_module.embed_query.assert_not_called()


def test_retrieve_maximum_results(
    db_session, monkeypatch, vector_metadata
):
    """Enforce the maximum number of retrieved chunks."""

    metadata = [
        dict(vector_metadata, chunk_index=index)
        for index in range(6)
    ]

    mock_vector_results(
        monkeypatch, metadata, [0.39] * 6
    )

    results = retrieval_module.retrieve_chunks(
        db_session,
        "What is the audit deadline?",
        max_results=3
    )

    assert len(results) == 3
    assert [chunk["chunk_index"] for chunk in results] == [0, 1, 2]


def test_retrieve_invalid_parameters(db_session):
    """Reject invalid retrieval inputs."""

    with pytest.raises(ValueError):
        retrieval_module.retrieve_chunks(db_session, "   ")

    with pytest.raises(ValueError):
        retrieval_module.retrieve_chunks(
            db_session, "Audit deadline?", max_results=0
        )