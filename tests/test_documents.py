"""
Project Control Room - Document Repository Testing

Tests document uploads, retrieval, downloads, metadata
updates, replacement, archiving, deletion, validation,
and role-based access restrictions.
"""

import os
import pytest

from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db, enable_foreign_keys
from backend.models import User, UserRole, Document, IndexingStatus

from unittest.mock import Mock

os.environ.setdefault(
    "SECRET_KEY", "control-room-test-only-secret-key"
)

from backend.security import hash_password
from backend.main import app

import backend.documents as documents_module


@pytest.fixture
def db_session():
    """Provide an isolated database session for testing."""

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
def client(db_session, tmp_path, monkeypatch):
    """Provide an isolated API client with mocked indexing."""

    # Create temporary document storage
    test_storage = tmp_path / "documents"
    test_storage.mkdir(parents=True, exist_ok=True)

    # Redirect document storage during testing
    monkeypatch.setattr(
        documents_module,
        "DOCUMENT_STORAGE",
        test_storage
    )

    # Simulate successful document indexing
    def mock_index_document(db, document, storage_root):
        document.indexing_status = IndexingStatus.INDEXED
        db.commit()
        db.refresh(document)
        return 1

    monkeypatch.setattr(
        documents_module,
        "index_document",
        Mock(side_effect=mock_index_document)
    )

    # Prevent changes to the live ChromaDB repository
    monkeypatch.setattr(
        documents_module,
        "remove_document_chunks",
        Mock(return_value=None)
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


@pytest.fixture
def reader_user(db_session):
    """Create a temporary reader account."""

    reader = User(
        first_name="Test",
        last_name="Reader",
        email="reader@example.com",
        password_hash=hash_password("TestPassword123!"),
        role=UserRole.READER,
        is_active=True
    )

    db_session.add(reader)
    db_session.commit()
    db_session.refresh(reader)

    return reader

@pytest.fixture
def analyst_user(db_session):
    """Create a temporary analyst account."""

    analyst = User(
        first_name="Test",
        last_name="Analyst",
        email="analyst@example.com",
        password_hash=hash_password("TestPassword123!"),
        role=UserRole.ANALYST,
        is_active=True
    )

    db_session.add(analyst)
    db_session.commit()
    db_session.refresh(analyst)

    return analyst


@pytest.fixture
def manager_user(db_session):
    """Create a temporary manager account."""

    manager = User(
        first_name="Test",
        last_name="Manager",
        email="manager@example.com",
        password_hash=hash_password("TestPassword123!"),
        role=UserRole.MANAGER,
        is_active=True
    )

    db_session.add(manager)
    db_session.commit()
    db_session.refresh(manager)

    return manager

def get_auth_headers(client, user):
    """Authenticate a test employee and return authorization headers."""

    login_response = client.post(
        "/auth/login",
        json={
            "email": user.email,
            "password": "TestPassword123!"
        }
    )

    assert login_response.status_code == 200

    token = login_response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}

@pytest.fixture
def sample_document():
    """Provide the original sample audit policy."""

    return (
        Path(__file__).parent
        / "fixtures"
        / "sample_audit_policy.txt"
    )

def test_upload_document_success(
    client, admin_user, sample_document, db_session, tmp_path
):
    """Verify successful document upload and physical file storage."""

    headers = get_auth_headers(client, admin_user)

    with sample_document.open("rb") as file:
        response = client.post(
            "/documents",
            headers=headers,
            data={
                "title": "Access Control Policy",
                "version": "1",
                "date_published": "2026-12-01T00:00:00"
            },
            files={
                "file": (sample_document.name, file, "text/plain")
            }
        )

    assert response.status_code == 201

    data = response.json()

    assert data["id"] is not None
    assert data["title"] == "Access Control Policy"
    assert data["file_name"] == "sample_audit_policy.txt"
    assert data["version"] == "1"
    assert data["file_type"] == "txt"
    assert data["uploaded_by_id"] == admin_user.id
    assert data["is_archived"] is False
    assert data["indexing_status"] == "Indexed"

    # Verify database record
    document = db_session.get(Document, data["id"])

    assert document is not None

    # Verify physical file storage
    stored_file = Path(document.file_path)

    assert stored_file.exists()
    assert stored_file.is_relative_to(tmp_path / "documents")
    assert stored_file.read_bytes() == sample_document.read_bytes()

def test_get_documents(
    client, admin_user, sample_document
):
    """Verify document listing and individual retrieval."""

    headers = get_auth_headers(client, admin_user)

    with sample_document.open("rb") as file:
        create_response = client.post(
            "/documents",
            headers=headers,
            data={
                "title": "Access Control Policy",
                "version": "1",
                "date_published": "2026-12-01T00:00:00"
            },
            files={
                "file": (sample_document.name, file, "text/plain")
            }
        )

    assert create_response.status_code == 201

    document_id = create_response.json()["id"]

    # Verify document listing
    list_response = client.get(
        "/documents",
        headers=headers
    )

    assert list_response.status_code == 200
    assert len(list_response.json()) == 1
    assert list_response.json()[0]["id"] == document_id
    assert list_response.json()[0]["title"] == "Access Control Policy"

    # Verify individual document retrieval
    get_response = client.get(
        f"/documents/{document_id}",
        headers=headers
    )

    assert get_response.status_code == 200
    assert get_response.json()["id"] == document_id
    assert get_response.json()["title"] == "Access Control Policy"

    # Verify nonexistent document handling
    invalid_response = client.get(
        "/documents/99999",
        headers=headers
    )

    assert invalid_response.status_code == 404
    assert invalid_response.json()["detail"] == "Document not found"   

def test_download_document(
    client, admin_user, sample_document
):
    """Verify document download and file integrity."""

    headers = get_auth_headers(client, admin_user)

    with sample_document.open("rb") as file:
        create_response = client.post(
            "/documents",
            headers=headers,
            data={
                "title": "Access Control Policy",
                "version": "1",
                "date_published": "2026-12-01T00:00:00"
            },
            files={
                "file": (sample_document.name, file, "text/plain")
            }
        )

    assert create_response.status_code == 201

    document_id = create_response.json()["id"]

    # Download the document
    response = client.get(
        f"/documents/{document_id}/download",
        headers=headers
    )

    assert response.status_code == 200

    # Verify download headers
    assert "attachment" in response.headers["content-disposition"]
    assert sample_document.name in response.headers["content-disposition"]

    # Verify downloaded file contents
    assert response.content == sample_document.read_bytes()

    # Verify nonexistent document handling
    invalid_response = client.get(
        "/documents/99999/download",
        headers=headers
    )

    assert invalid_response.status_code == 404
    assert invalid_response.json()["detail"] == "Document not found"

def test_update_document_metadata(
    client, admin_user, sample_document, db_session
):
    """Verify metadata updates preserve unchanged document fields."""

    headers = get_auth_headers(client, admin_user)

    with sample_document.open("rb") as file:
        create_response = client.post(
            "/documents",
            headers=headers,
            data={
                "title": "Access Control Policy",
                "version": "1",
                "date_published": "2026-12-01T00:00:00"
            },
            files={
                "file": (sample_document.name, file, "text/plain")
            }
        )

    assert create_response.status_code == 201

    original = create_response.json()
    document_id = original["id"]

    document = db_session.get(Document, document_id)
    original_path = document.file_path

    # Update document metadata
    response = client.patch(
        f"/documents/{document_id}/metadata",
        headers=headers,
        json={"title": "Internal Audit Policy"}
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["id"] == document_id
    assert updated["title"] == "Internal Audit Policy"

    # Verify unchanged fields
    for field in [
        "file_name",
        "file_type",
        "version",
        "date_published",
        "uploaded_by_id",
        "is_archived",
        "indexing_status"
    ]:
        assert updated[field] == original[field]

    # Verify database persistence
    db_session.refresh(document)

    assert document.title == "Internal Audit Policy"
    assert document.file_path == original_path

    # Verify physical file remains unchanged
    assert Path(original_path).exists()
    assert Path(original_path).read_bytes() == sample_document.read_bytes()

def test_replace_document(
    client, admin_user, sample_document, db_session
):
    """Verify document replacement and old file cleanup."""

    headers = get_auth_headers(client, admin_user)

    with sample_document.open("rb") as file:
        create_response = client.post(
            "/documents",
            headers=headers,
            data={
                "title": "Access Control Policy",
                "version": "1",
                "date_published": "2026-12-01T00:00:00"
            },
            files={
                "file": (sample_document.name, file, "text/plain")
            }
        )

    assert create_response.status_code == 201

    original = create_response.json()
    document_id = original["id"]

    document = db_session.get(Document, document_id)
    original_path = Path(document.file_path)

    replacement_document = (
        sample_document.parent / "sample_audit_policy_v2.txt"
    )

    # Replace the existing document
    with replacement_document.open("rb") as file:
        response = client.patch(
            f"/documents/{document_id}/replace",
            headers=headers,
            data={
                "version": "2",
                "date_published": "2026-12-09T00:00:00"
            },
            files={
                "file": (
                    replacement_document.name,
                    file,
                    "text/plain"
                )
            }
        )

    assert response.status_code == 200

    updated = response.json()

    assert updated["id"] == document_id
    assert updated["title"] == original["title"]
    assert updated["version"] == "2"
    assert updated["file_name"] == replacement_document.name
    assert updated["indexing_status"] == "Indexed"
    assert updated["uploaded_by_id"] == original["uploaded_by_id"]
    assert updated["is_archived"] is False

    # Verify database changes
    db_session.refresh(document)

    new_path = Path(document.file_path)

    assert new_path != original_path
    assert new_path.exists()
    assert not original_path.exists()

    # Verify replacement file integrity
    assert new_path.read_bytes() == replacement_document.read_bytes()

    # Verify replacement download
    download_response = client.get(
        f"/documents/{document_id}/download",
        headers=headers
    )

    assert download_response.status_code == 200
    assert download_response.content == replacement_document.read_bytes()

def test_archive_document(
    client, admin_user, sample_document, db_session
):
    """Verify document archiving and repository filtering."""

    headers = get_auth_headers(client, admin_user)

    with sample_document.open("rb") as file:
        create_response = client.post(
            "/documents",
            headers=headers,
            data={
                "title": "Access Control Policy",
                "version": "1",
                "date_published": "2026-12-01T00:00:00"
            },
            files={
                "file": (sample_document.name, file, "text/plain")
            }
        )

    assert create_response.status_code == 201

    document_id = create_response.json()["id"]

    document = db_session.get(Document, document_id)
    original_path = Path(document.file_path)

    # Archive the document
    response = client.patch(
        f"/documents/{document_id}/archive",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["is_archived"] is True
    assert response.json()["indexing_status"] == "Archived"

    # Verify archived documents are excluded by default
    list_response = client.get(
        "/documents",
        headers=headers
    )

    assert list_response.status_code == 200
    assert list_response.json() == []

    # Verify archived documents can still be retrieved
    get_response = client.get(
        f"/documents/{document_id}",
        headers=headers
    )

    assert get_response.status_code == 200
    assert get_response.json()["is_archived"] is True

    # Verify database persistence
    db_session.refresh(document)

    assert document.is_archived is True

    # Verify archiving preserves the physical file
    assert original_path.exists()
    assert original_path.read_bytes() == sample_document.read_bytes()

def test_replace_archived_document(
    client, admin_user, sample_document, db_session
):
    """Verify archived documents cannot be replaced."""

    headers = get_auth_headers(client, admin_user)

    with sample_document.open("rb") as file:
        create_response = client.post(
            "/documents",
            headers=headers,
            data={
                "title": "Access Control Policy",
                "version": "1",
                "date_published": "2026-12-01T00:00:00"
            },
            files={
                "file": (sample_document.name, file, "text/plain")
            }
        )

    assert create_response.status_code == 201

    document_id = create_response.json()["id"]

    document = db_session.get(Document, document_id)
    original_path = Path(document.file_path)

    # Archive the document
    archive_response = client.patch(
        f"/documents/{document_id}/archive",
        headers=headers
    )

    assert archive_response.status_code == 200

    archived = archive_response.json()

    replacement_document = (
        sample_document.parent / "sample_audit_policy_v2.txt"
    )

    # Capture existing physical files
    original_files = set(original_path.parent.iterdir())

    # Attempt to replace the archived document
    with replacement_document.open("rb") as file:
        response = client.patch(
            f"/documents/{document_id}/replace",
            headers=headers,
            data={
                "version": "2",
                "date_published": "2026-12-09T00:00:00"
            },
            files={
                "file": (
                    replacement_document.name,
                    file,
                    "text/plain"
                )
            }
        )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Archived documents cannot be replaced."
    )

    # Verify database record remains unchanged
    get_response = client.get(
        f"/documents/{document_id}",
        headers=headers
    )

    assert get_response.status_code == 200
    assert get_response.json() == archived

    db_session.refresh(document)

    assert document.is_archived is True
    assert Path(document.file_path) == original_path

    # Verify original file remains intact
    assert original_path.exists()
    assert original_path.read_bytes() == sample_document.read_bytes()

    # Verify no orphan replacement files were created
    assert set(original_path.parent.iterdir()) == original_files

def test_delete_document(
    client, admin_user, sample_document, db_session
):
    """Verify permanent database and physical file deletion."""

    headers = get_auth_headers(client, admin_user)

    with sample_document.open("rb") as file:
        create_response = client.post(
            "/documents",
            headers=headers,
            data={
                "title": "Access Control Policy",
                "version": "1",
                "date_published": "2026-12-01T00:00:00"
            },
            files={
                "file": (sample_document.name, file, "text/plain")
            }
        )

    assert create_response.status_code == 201

    document_id = create_response.json()["id"]

    document = db_session.get(Document, document_id)

    assert document is not None

    stored_file = Path(document.file_path)

    assert stored_file.exists()

    # Permanently delete the document
    response = client.delete(
        f"/documents/{document_id}",
        headers=headers
    )

    assert response.status_code == 204

    # Verify database record was deleted
    assert db_session.get(Document, document_id) is None

    # Verify physical file was deleted
    assert not stored_file.exists()

    # Verify deleted document cannot be retrieved
    get_response = client.get(
        f"/documents/{document_id}",
        headers=headers
    )

    assert get_response.status_code == 404
    assert get_response.json()["detail"] == "Document not found"

    # Verify deleted document cannot be downloaded
    download_response = client.get(
        f"/documents/{document_id}/download",
        headers=headers
    )

    assert download_response.status_code == 404

    # Verify repeated deletion is rejected
    delete_response = client.delete(
        f"/documents/{document_id}",
        headers=headers
    )

    assert delete_response.status_code == 404

def test_document_file_validation(
    client, admin_user, db_session, tmp_path
):
    """Verify invalid document uploads are rejected."""

    headers = get_auth_headers(client, admin_user)

    payload = {
        "title": "Invalid Document Test",
        "version": "1",
        "date_published": "2026-12-01T00:00:00"
    }

    # Reject unsupported file extensions
    unsupported_response = client.post(
        "/documents",
        headers=headers,
        data=payload,
        files={
            "file": (
                "unsupported.xyz",
                b"Unsupported file content",
                "application/octet-stream"
            )
        }
    )

    assert unsupported_response.status_code == 415
    assert unsupported_response.json()["detail"] == (
        "Unsupported file type"
    )

    # Reject empty files
    empty_response = client.post(
        "/documents",
        headers=headers,
        data=payload,
        files={
            "file": ("empty.txt", b"", "text/plain")
        }
    )

    assert empty_response.status_code == 400
    assert empty_response.json()["detail"] == "File is empty"

    # Reject files exceeding the 25 MB limit
    oversized_response = client.post(
        "/documents",
        headers=headers,
        data=payload,
        files={
            "file": (
                "oversized.txt",
                b"a" * (25 * 1024 * 1024 + 1),
                "text/plain"
            )
        }
    )

    assert oversized_response.status_code == 413

    # Verify no database records were created
    assert db_session.query(Document).count() == 0

    # Verify no physical files were created
    assert list((tmp_path / "documents").iterdir()) == []

def test_document_access_permissions(
    client, admin_user, manager_user,
    analyst_user, reader_user, sample_document
):
    """Verify authentication and role-based document permissions."""

    admin_headers = get_auth_headers(client, admin_user)
    manager_headers = get_auth_headers(client, manager_user)
    analyst_headers = get_auth_headers(client, analyst_user)
    reader_headers = get_auth_headers(client, reader_user)

    payload = {
        "title": "Access Control Policy",
        "version": "1",
        "date_published": "2026-12-01T00:00:00"
    }

    file_content = sample_document.read_bytes()

    def upload_document(headers):
        return client.post(
            "/documents",
            headers=headers,
            data=payload,
            files={
                "file": (
                    sample_document.name,
                    file_content,
                    "text/plain"
                )
            }
        )

    # Verify authentication is required
    assert upload_document({}).status_code == 401
    assert client.get("/documents").status_code == 401

    # Verify administrator upload
    admin_response = upload_document(admin_headers)
    assert admin_response.status_code == 201

    document_id = admin_response.json()["id"]

    # Verify manager upload
    manager_response = upload_document(manager_headers)
    assert manager_response.status_code == 201

    assert manager_response.json()["uploaded_by_id"] == manager_user.id

    # Verify all authenticated roles have read access
    for headers in [
        admin_headers,
        manager_headers,
        analyst_headers,
        reader_headers
    ]:
        assert client.get(
            "/documents",
            headers=headers
        ).status_code == 200

        assert client.get(
            f"/documents/{document_id}",
            headers=headers
        ).status_code == 200

        download_response = client.get(
            f"/documents/{document_id}/download",
            headers=headers
        )

        assert download_response.status_code == 200
        assert download_response.content == file_content

    # Verify analyst and reader mutation restrictions
    for headers in [analyst_headers, reader_headers]:

        assert upload_document(headers).status_code == 403

        assert client.patch(
            f"/documents/{document_id}/metadata",
            headers=headers,
            json={"title": "Unauthorized update"}
        ).status_code == 403

        assert client.patch(
            f"/documents/{document_id}/replace",
            headers=headers,
            data={
                "version": "2",
                "date_published": "2026-12-09T00:00:00"
            },
            files={
                "file": (
                    sample_document.name,
                    file_content,
                    "text/plain"
                )
            }
        ).status_code == 403

        assert client.patch(
            f"/documents/{document_id}/archive",
            headers=headers
        ).status_code == 403

        assert client.delete(
            f"/documents/{document_id}",
            headers=headers
        ).status_code == 403

    # Verify manager mutation permissions
    assert client.patch(
        f"/documents/{document_id}/metadata",
        headers=manager_headers,
        json={"title": "Manager Updated Policy"}
    ).status_code == 200

    assert client.patch(
        f"/documents/{document_id}/replace",
        headers=manager_headers,
        data={
            "version": "2",
            "date_published": "2026-12-09T00:00:00"
        },
        files={
            "file": (
                sample_document.name,
                file_content,
                "text/plain"
            )
        }
    ).status_code == 200

    assert client.patch(
        f"/documents/{document_id}/archive",
        headers=manager_headers
    ).status_code == 200

    assert client.delete(
        f"/documents/{document_id}",
        headers=manager_headers
    ).status_code == 204