"""
Project Control Room - AI API Testing

Tests AI authentication, service health, repository statistics,
grounded responses, citation validation and service failures.
"""

import os
import pytest

from datetime import datetime, timezone
from unittest.mock import Mock

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db, enable_foreign_keys
from backend.models import (
    User,
    UserRole,
    Document,
    DocumentFileType,
    IndexingStatus
)

os.environ.setdefault(
    "SECRET_KEY", "control-room-test-only-secret-key"
)

from backend.security import hash_password
from backend.main import app

import backend.ai as ai_module


@pytest.fixture
def db_session():
    """Provide an isolated database session."""

    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    event.listen(test_engine, "connect", enable_foreign_keys)
    Base.metadata.create_all(test_engine)

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine
    )

    db = TestingSessionLocal()

    try:
        yield db
    finally:
        db.close()
        test_engine.dispose()


@pytest.fixture
def client(db_session, monkeypatch):
    """Provide an isolated API client with mocked AI services."""

    collection = Mock()
    collection.count.return_value = 0

    monkeypatch.setattr(
        ai_module, "get_collection", lambda: collection
    )

    monkeypatch.setattr(
        ai_module, "check_ollama_health", lambda: True
    )

    monkeypatch.setattr(
        ai_module, "retrieve_chunks", Mock(return_value=[])
    )

    monkeypatch.setattr(
        ai_module, "generate_answer", Mock(
            side_effect=AssertionError(
                "Unexpected AI generation call."
            )
        )
    )

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    test_client = TestClient(app)

    try:
        yield test_client
    finally:
        test_client.close()
        app.dependency_overrides.clear()


@pytest.fixture
def admin_user(db_session):
    """Create a temporary administrator account."""

    admin = User(
        first_name="Test",
        last_name="Admin",
        email="admin@example.com",
        password_hash=hash_password("TestPassword123!"),
        role=UserRole.ADMIN,
        is_active=True
    )

    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)

    return admin


def get_auth_headers(client, user):
    """Authenticate a test employee."""

    response = client.post(
        "/auth/login",
        json={
            "email": user.email,
            "password": "TestPassword123!"
        }
    )

    assert response.status_code == 200

    return {
        "Authorization": f"Bearer {response.json()['access_token']}"
    }


@pytest.fixture
def sample_chunks():
    """Provide controlled document context."""

    return [
        {
            "document_id": 1,
            "title": "Internal Audit Policy",
            "version": "2",
            "file_name": "audit_policy.txt",
            "date_published": "2026-12-10T00:00:00",
            "chunk_index": 0,
            "text": "Critical audit findings must be remediated within 15 days.",
            "distance": 0.39
        }
    ]

def test_ai_requires_authentication(client):
    """Verify all AI endpoints require authentication."""

    assert client.get("/ai/health").status_code == 401
    assert client.get("/ai/stats").status_code == 401

    response = client.post(
        "/ai/ask",
        json={"question": "What is the audit deadline?"}
    )

    assert response.status_code == 401


def test_ai_healthy_services(client, admin_user):
    """Verify healthy AI service reporting."""

    headers = get_auth_headers(client, admin_user)

    response = client.get("/ai/health", headers=headers)

    assert response.status_code == 200

    assert response.json() == {
        "status": "ok",
        "chromadb": "ok",
        "ollama": "connected"
    }


def test_ai_degraded_services(client, admin_user, monkeypatch):
    """Verify unavailable Ollama reporting."""

    headers = get_auth_headers(client, admin_user)

    monkeypatch.setattr(
        ai_module, "check_ollama_health", lambda: False
    )

    response = client.get("/ai/health", headers=headers)

    assert response.status_code == 200

    assert response.json() == {
        "status": "degraded",
        "chromadb": "ok",
        "ollama": "unavailable"
    }


def test_ai_empty_repository_stats(client, admin_user):
    """Verify statistics for an empty repository."""

    headers = get_auth_headers(client, admin_user)

    response = client.get("/ai/stats", headers=headers)

    assert response.status_code == 200

    assert response.json() == {
        "indexed_documents": 0,
        "total_chunks": 0,
        "model": ai_module.OLLAMA_MODEL
    }

@pytest.mark.parametrize(
    "citation",
    ["[Source 1]", "[Source1]", "[Source  1]"]
)
def test_ai_valid_answer(
    client, admin_user, monkeypatch, sample_chunks, citation
):
    """Verify grounded answers and source metadata."""

    headers = get_auth_headers(client, admin_user)

    monkeypatch.setattr(
        ai_module,
        "retrieve_chunks",
        Mock(return_value=sample_chunks)
    )

    monkeypatch.setattr(
        ai_module,
        "generate_answer",
        Mock(return_value=f"The deadline is 15 days. {citation}")
    )

    response = client.post(
        "/ai/ask",
        headers=headers,
        json={"question": "What is the critical audit deadline?"}
    )

    assert response.status_code == 200

    data = response.json()

    assert "15 days" in data["answer"]
    assert citation in data["answer"]
    assert len(data["sources"]) == 1
    assert data["sources"][0]["document_id"] == 1
    assert data["sources"][0]["version"] == "2"
    assert data["disclaimer"] == ai_module.AI_DISCLAIMER

def test_ai_insufficient_context(client, admin_user):
    """Verify unrelated questions do not trigger generation."""

    headers = get_auth_headers(client, admin_user)

    response = client.post(
        "/ai/ask",
        headers=headers,
        json={"question": "How do I bake a chocolate cake?"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["answer"] == ai_module.INSUFFICIENT_CONTEXT_RESPONSE
    assert data["sources"] == []

    ai_module.generate_answer.assert_not_called()

def test_ai_missing_citation(
    client, admin_user, monkeypatch, sample_chunks
):
    """Reject generated answers without citations."""

    headers = get_auth_headers(client, admin_user)

    monkeypatch.setattr(
        ai_module,
        "retrieve_chunks",
        Mock(return_value=sample_chunks)
    )

    monkeypatch.setattr(
        ai_module,
        "generate_answer",
        Mock(return_value="The deadline is 15 days.")
    )

    response = client.post(
        "/ai/ask",
        headers=headers,
        json={"question": "What is the audit deadline?"}
    )

    assert response.status_code == 200
    assert response.json()["answer"] == ai_module.INSUFFICIENT_CONTEXT_RESPONSE
    assert response.json()["sources"] == []

@pytest.mark.parametrize(
    "citation",
    ["[Source 1] [Source 2]", "[Source2]", "[Source0]"]
)
def test_ai_invalid_citation(
    client, admin_user, monkeypatch, sample_chunks, citation
):
    """Reject citations referencing nonexistent sources."""

    headers = get_auth_headers(client, admin_user)

    monkeypatch.setattr(
        ai_module,
        "retrieve_chunks",
        Mock(return_value=sample_chunks)
    )

    monkeypatch.setattr(
        ai_module,
        "generate_answer",
        Mock(return_value=f"The deadline is 15 days. {citation}")
    )

    response = client.post(
        "/ai/ask",
        headers=headers,
        json={"question": "What is the audit deadline?"}
    )

    assert response.status_code == 200
    assert response.json()["answer"] == ai_module.INSUFFICIENT_CONTEXT_RESPONSE
    assert response.json()["sources"] == []

def test_ai_question_validation(client, admin_user):
    """Reject empty, whitespace-only and oversized questions."""

    headers = get_auth_headers(client, admin_user)

    for question in ["", "   ", "a" * 2001]:

        response = client.post(
            "/ai/ask",
            headers=headers,
            json={"question": question}
        )

        assert response.status_code == 422

    ai_module.retrieve_chunks.assert_not_called()
    ai_module.generate_answer.assert_not_called()

def test_ai_generation_failure(
    client, admin_user, monkeypatch, sample_chunks
):
    """Verify graceful handling of unavailable AI generation."""

    headers = get_auth_headers(client, admin_user)

    monkeypatch.setattr(
        ai_module,
        "retrieve_chunks",
        Mock(return_value=sample_chunks)
    )

    monkeypatch.setattr(
        ai_module,
        "generate_answer",
        Mock(side_effect=RuntimeError("Ollama unavailable"))
    )

    response = client.post(
        "/ai/ask",
        headers=headers,
        json={"question": "What is the audit deadline?"}
    )

    assert response.status_code == 503

    assert response.json() == {
        "detail": "AI generation is unavailable."
    }

def test_ai_chromadb_unavailable(
    client, admin_user, monkeypatch
):
    """Verify degraded health when ChromaDB is unavailable."""

    headers = get_auth_headers(client, admin_user)

    monkeypatch.setattr(
        ai_module,
        "get_collection",
        Mock(side_effect=RuntimeError("ChromaDB unavailable"))
    )

    response = client.get("/ai/health", headers=headers)

    assert response.status_code == 200
    assert response.json() == {
        "status": "degraded",
        "chromadb": "unavailable",
        "ollama": "connected"
    }


def test_ai_stats_failure(
    client, admin_user, monkeypatch
):
    """Verify graceful handling of unavailable statistics."""

    headers = get_auth_headers(client, admin_user)

    monkeypatch.setattr(
        ai_module,
        "get_collection",
        Mock(side_effect=RuntimeError("ChromaDB unavailable"))
    )

    response = client.get("/ai/stats", headers=headers)

    assert response.status_code == 503
    assert response.json() == {
        "detail": "ChromaDB is unavailable"
    }


def test_ai_retrieval_failure(
    client, admin_user, monkeypatch
):
    """Verify retrieval failures do not trigger generation."""

    headers = get_auth_headers(client, admin_user)

    monkeypatch.setattr(
        ai_module,
        "retrieve_chunks",
        Mock(side_effect=RuntimeError("Retrieval unavailable"))
    )

    response = client.post(
        "/ai/ask",
        headers=headers,
        json={"question": "What is the audit deadline?"}
    )

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Document retrieval is unavailable."
    }

    ai_module.generate_answer.assert_not_called()

def test_ai_populated_repository_stats(
    client, db_session, admin_user, monkeypatch
):
    """Count only active, successfully indexed documents."""

    headers = get_auth_headers(client, admin_user)

    scenarios = [
        (IndexingStatus.INDEXED, False),
        (IndexingStatus.INDEXED, False),
        (IndexingStatus.INDEXED, True),
        (IndexingStatus.ARCHIVED, True),
        (IndexingStatus.PENDING, False),
        (IndexingStatus.FAILED, False),
        (IndexingStatus.UNSUPPORTED, False),
        (IndexingStatus.PROCESSING, False)
    ]

    for index, (status, archived) in enumerate(scenarios):

        document = Document(
            title=f"Test Document {index}",
            file_name=f"test_{index}.txt",
            file_path=f"test_{index}.txt",
            version="1",
            file_type=DocumentFileType.TXT,
            date_published=datetime.now(timezone.utc),
            uploaded_by_id=admin_user.id,
            indexing_status=status,
            is_archived=archived
        )

        db_session.add(document)

    db_session.commit()

    collection = Mock()
    collection.count.return_value = 6

    monkeypatch.setattr(
        ai_module, "get_collection", lambda: collection
    )

    response = client.get("/ai/stats", headers=headers)

    assert response.status_code == 200

    assert response.json() == {
        "indexed_documents": 2,
        "total_chunks": 6,
        "model": ai_module.OLLAMA_MODEL
    }
