"""
Project Control Room - Questionnaire Testing

Tests questionnaire creation, retrieval, filtering,
updates, status management, assignment validation,
attachment management, and role-based permissions.
"""

import os
import pytest

from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db, enable_foreign_keys
from backend.models import (
    User,
    UserRole,
    Questionnaire,
    QuestionnaireAttachment
)

os.environ.setdefault(
    "SECRET_KEY", "control-room-test-only-secret-key"
)

from backend.security import hash_password
from backend.main import app

import backend.questionnaires as questionnaires_module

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
    """Provide an isolated API client and attachment storage."""

    attachment_storage = tmp_path / "questionnaire_attachments"
    attachment_storage.mkdir()

    monkeypatch.setattr(
        questionnaires_module,
        "ATTACHMENT_STORAGE",
        attachment_storage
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
def questionnaire_payload(analyst_user):
    """Provide valid questionnaire creation data."""

    return {
        "client": "Test Financial Services",
        "line_of_business": "Technology",
        "application_in_scope": "Identity and Access Management",
        "deadline": "2026-12-31T23:59:00",
        "questions": "Describe your access review process.",
        "analyst_assigned_id": analyst_user.id
    }

def test_create_questionnaire_success(
    client, admin_user, questionnaire_payload
):
    """Verify questionnaire creation and default values."""

    headers = get_auth_headers(client, admin_user)

    response = client.post(
        "/questionnaires",
        headers=headers,
        json=questionnaire_payload
    )

    assert response.status_code == 201

    data = response.json()

    assert data["id"] is not None
    assert data["client"] == questionnaire_payload["client"]
    assert data["line_of_business"] == "Technology"
    assert data["application_in_scope"] == "Identity and Access Management"
    assert data["questions"] == questionnaire_payload["questions"]
    assert data["analyst_assigned_id"] == questionnaire_payload["analyst_assigned_id"]
    assert data["status"] == "Not Started"
    assert data["date_entered"] is not None
    assert data["date_completed"] is None

def test_get_questionnaires(
    client, admin_user, questionnaire_payload
):
    """Verify questionnaire retrieval and filtering."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/questionnaires",
        headers=headers,
        json=questionnaire_payload
    )

    assert create_response.status_code == 201

    questionnaire_id = create_response.json()["id"]

    response = client.get(
        "/questionnaires",
        headers=headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == questionnaire_id

    detail_response = client.get(
        f"/questionnaires/{questionnaire_id}",
        headers=headers
    )

    assert detail_response.status_code == 200
    assert detail_response.json() == create_response.json()

    filters = [
        {"questionnaire_status": "Not Started"},
        {
            "analyst_assigned_id":
                questionnaire_payload["analyst_assigned_id"]
        },
        {"client": "Test Financial Services"},
        {"line_of_business": "Technology"}
    ]

    for filter_params in filters:
        filtered_response = client.get(
            "/questionnaires",
            headers=headers,
            params=filter_params
        )

        assert filtered_response.status_code == 200
        assert len(filtered_response.json()) == 1
        assert filtered_response.json()[0]["id"] == questionnaire_id

    empty_response = client.get(
        "/questionnaires",
        headers=headers,
        params={"questionnaire_status": "Completed"}
    )

    assert empty_response.status_code == 200
    assert empty_response.json() == []

    missing_response = client.get(
        "/questionnaires/99999",
        headers=headers
    )

    assert missing_response.status_code == 404
    assert missing_response.json()["detail"] == "Questionnaire not found"

def test_update_questionnaire(
    client, admin_user, questionnaire_payload
):
    """Verify partial updates and required field validation."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/questionnaires",
        headers=headers,
        json=questionnaire_payload
    )

    assert create_response.status_code == 201

    original = create_response.json()
    questionnaire_id = original["id"]

    response = client.patch(
        f"/questionnaires/{questionnaire_id}",
        headers=headers,
        json={
            "client": "Updated Financial Services",
            "questions": "Updated access review questions."
        }
    )

    assert response.status_code == 200

    expected = original.copy()
    expected["client"] = "Updated Financial Services"
    expected["questions"] = "Updated access review questions."

    assert response.json() == expected

    required_fields = [
        "client",
        "line_of_business",
        "application_in_scope",
        "deadline"
    ]

    for field in required_fields:
        invalid_response = client.patch(
            f"/questionnaires/{questionnaire_id}",
            headers=headers,
            json={field: None}
        )

        assert invalid_response.status_code == 422
        assert invalid_response.json()["detail"] == (
            f"{field} cannot be null"
        )

    unchanged_response = client.get(
        f"/questionnaires/{questionnaire_id}",
        headers=headers
    )

    assert unchanged_response.status_code == 200
    assert unchanged_response.json() == expected

    clear_response = client.patch(
        f"/questionnaires/{questionnaire_id}",
        headers=headers,
        json={"questions": None}
    )

    assert clear_response.status_code == 200
    assert clear_response.json()["questions"] is None

def test_questionnaire_status_lifecycle(
    client, admin_user, questionnaire_payload
):
    """Verify status transitions and completion timestamps."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/questionnaires",
        headers=headers,
        json=questionnaire_payload
    )

    assert create_response.status_code == 201

    questionnaire_id = create_response.json()["id"]
    endpoint = f"/questionnaires/{questionnaire_id}/status"

    for new_status in ["In Progress", "In Review"]:
        response = client.patch(
            endpoint,
            headers=headers,
            json={"status": new_status}
        )

        assert response.status_code == 200
        assert response.json()["status"] == new_status
        assert response.json()["date_completed"] is None

    completed_response = client.patch(
        endpoint,
        headers=headers,
        json={"status": "Completed"}
    )

    assert completed_response.status_code == 200
    assert completed_response.json()["status"] == "Completed"

    completion_date = completed_response.json()["date_completed"]

    assert completion_date is not None

    repeat_response = client.patch(
        endpoint,
        headers=headers,
        json={"status": "Completed"}
    )

    assert repeat_response.status_code == 200
    assert repeat_response.json()["date_completed"] == completion_date

    reopen_response = client.patch(
        endpoint,
        headers=headers,
        json={"status": "In Progress"}
    )

    assert reopen_response.status_code == 200
    assert reopen_response.json()["status"] == "In Progress"
    assert reopen_response.json()["date_completed"] is None

def test_questionnaire_assignment(
    client,
    db_session,
    admin_user,
    reader_user,
    analyst_user,
    manager_user,
    questionnaire_payload
):
    """Verify reassignment and employee eligibility."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/questionnaires",
        headers=headers,
        json=questionnaire_payload
    )

    assert create_response.status_code == 201

    questionnaire_id = create_response.json()["id"]
    endpoint = f"/questionnaires/{questionnaire_id}/assign"

    response = client.patch(
        endpoint,
        headers=headers,
        json={"analyst_assigned_id": manager_user.id}
    )

    assert response.status_code == 200
    assert response.json()["analyst_assigned_id"] == manager_user.id

    missing_response = client.patch(
        endpoint,
        headers=headers,
        json={"analyst_assigned_id": 99999}
    )

    assert missing_response.status_code == 404
    assert missing_response.json()["detail"] == (
        "Assigned analyst not found"
    )

    reader_response = client.patch(
        endpoint,
        headers=headers,
        json={"analyst_assigned_id": reader_user.id}
    )

    assert reader_response.status_code == 400
    assert reader_response.json()["detail"] == (
        "Assigned user must have an eligible role"
    )

    analyst_user.is_active = False
    db_session.commit()

    inactive_response = client.patch(
        endpoint,
        headers=headers,
        json={"analyst_assigned_id": analyst_user.id}
    )

    assert inactive_response.status_code == 400
    assert inactive_response.json()["detail"] == (
        "Assigned analyst is inactive"
    )

    unchanged_response = client.get(
        f"/questionnaires/{questionnaire_id}",
        headers=headers
    )

    assert unchanged_response.status_code == 200
    assert unchanged_response.json()["analyst_assigned_id"] == manager_user.id

    analyst_user.is_active = True
    db_session.commit()

    restore_response = client.patch(
        endpoint,
        headers=headers,
        json={"analyst_assigned_id": analyst_user.id}
    )

    assert restore_response.status_code == 200
    assert restore_response.json()["analyst_assigned_id"] == analyst_user.id

@pytest.fixture
def sample_attachment():
    """Provide a valid sample attachment."""

    return (
        Path(__file__).parent
        / "fixtures"
        / "sample_audit_policy.txt"
    )


@pytest.fixture
def created_questionnaire(
    client, admin_user, questionnaire_payload
):
    """Create a questionnaire for attachment testing."""

    headers = get_auth_headers(client, admin_user)

    response = client.post(
        "/questionnaires",
        headers=headers,
        json=questionnaire_payload
    )

    assert response.status_code == 201

    return response.json()


def upload_test_attachment(
    client, headers, questionnaire_id, file_path
):
    """Upload a sample questionnaire attachment."""

    with file_path.open("rb") as file:
        return client.post(
            f"/questionnaires/{questionnaire_id}/attachments",
            headers=headers,
            files={
                "file": (
                    file_path.name,
                    file,
                    "text/plain"
                )
            }
        )

def test_questionnaire_attachment_upload(
    client,
    db_session,
    admin_user,
    created_questionnaire,
    sample_attachment
):
    """Verify multiple attachments and physical storage."""

    headers = get_auth_headers(client, admin_user)
    questionnaire_id = created_questionnaire["id"]

    first_response = upload_test_attachment(
        client,
        headers,
        questionnaire_id,
        sample_attachment
    )

    assert first_response.status_code == 201

    first = first_response.json()

    assert first["questionnaire_id"] == questionnaire_id
    assert first["file_name"] == sample_attachment.name
    assert first["file_type"] == "txt"
    assert first["uploaded_by_id"] == admin_user.id
    assert first["uploaded_at"] is not None
    assert "file_path" not in first

    record = db_session.get(
        QuestionnaireAttachment, first["id"]
    )

    assert record is not None

    stored_path = Path(record.file_path)

    assert stored_path.is_file()
    assert stored_path.parent == questionnaires_module.ATTACHMENT_STORAGE
    assert stored_path.read_bytes() == sample_attachment.read_bytes()

    second_file = (
        sample_attachment.parent
        / "sample_audit_policy_v2.txt"
    )

    second_response = upload_test_attachment(
        client,
        headers,
        questionnaire_id,
        second_file
    )

    assert second_response.status_code == 201

    second = second_response.json()

    assert second["id"] != first["id"]

    list_response = client.get(
        f"/questionnaires/{questionnaire_id}/attachments",
        headers=headers
    )

    assert list_response.status_code == 200

    attachments = list_response.json()

    assert len(attachments) == 2
    assert attachments[0]["id"] == second["id"]
    assert attachments[1]["id"] == first["id"]

    assert all(
        "file_path" not in attachment
        for attachment in attachments
    )

    assert len(
        list(questionnaires_module.ATTACHMENT_STORAGE.iterdir())
    ) == 2

def test_questionnaire_attachment_download(
    client,
    admin_user,
    created_questionnaire,
    sample_attachment
):
    """Verify attachment downloads and missing records."""

    headers = get_auth_headers(client, admin_user)
    questionnaire_id = created_questionnaire["id"]

    upload_response = upload_test_attachment(
        client,
        headers,
        questionnaire_id,
        sample_attachment
    )

    assert upload_response.status_code == 201

    attachment_id = upload_response.json()["id"]

    response = client.get(
        f"/questionnaires/{questionnaire_id}/attachments/"
        f"{attachment_id}/download",
        headers=headers
    )

    assert response.status_code == 200
    assert response.content == sample_attachment.read_bytes()

    assert sample_attachment.name in (
        response.headers["content-disposition"]
    )

    missing_response = client.get(
        f"/questionnaires/{questionnaire_id}/attachments/"
        "99999/download",
        headers=headers
    )

    assert missing_response.status_code == 404
    assert missing_response.json()["detail"] == (
        "Questionnaire attachment not found"
    )

    wrong_parent_response = client.get(
        f"/questionnaires/99999/attachments/"
        f"{attachment_id}/download",
        headers=headers
    )

    assert wrong_parent_response.status_code == 404

def test_questionnaire_attachment_delete(
    client,
    db_session,
    admin_user,
    created_questionnaire,
    sample_attachment
):
    """Verify database and physical attachment deletion."""

    headers = get_auth_headers(client, admin_user)
    questionnaire_id = created_questionnaire["id"]

    upload_response = upload_test_attachment(
        client,
        headers,
        questionnaire_id,
        sample_attachment
    )

    assert upload_response.status_code == 201

    attachment_id = upload_response.json()["id"]

    record = db_session.get(
        QuestionnaireAttachment, attachment_id
    )

    assert record is not None

    stored_path = Path(record.file_path)

    assert stored_path.is_file()

    endpoint = (
        f"/questionnaires/{questionnaire_id}/attachments/"
        f"{attachment_id}"
    )

    response = client.delete(
        endpoint,
        headers=headers
    )

    assert response.status_code == 204

    assert db_session.get(
        QuestionnaireAttachment, attachment_id
    ) is None

    assert not stored_path.exists()

    list_response = client.get(
        f"/questionnaires/{questionnaire_id}/attachments",
        headers=headers
    )

    assert list_response.status_code == 200
    assert list_response.json() == []

    download_response = client.get(
        f"{endpoint}/download",
        headers=headers
    )

    assert download_response.status_code == 404

    repeat_response = client.delete(
        endpoint,
        headers=headers
    )

    assert repeat_response.status_code == 404

    questionnaire_response = client.get(
        f"/questionnaires/{questionnaire_id}",
        headers=headers
    )

    assert questionnaire_response.status_code == 200

def test_questionnaire_attachment_validation(
    client,
    db_session,
    admin_user,
    created_questionnaire
):
    """Reject invalid attachments without leaving stored files."""

    headers = get_auth_headers(client, admin_user)
    questionnaire_id = created_questionnaire["id"]

    endpoint = (
        f"/questionnaires/{questionnaire_id}/attachments"
    )

    unsupported_response = client.post(
        endpoint,
        headers=headers,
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

    empty_response = client.post(
        endpoint,
        headers=headers,
        files={
            "file": (
                "empty.txt",
                b"",
                "text/plain"
            )
        }
    )

    assert empty_response.status_code == 400
    assert empty_response.json()["detail"] == "File is empty"

    oversized_response = client.post(
        endpoint,
        headers=headers,
        files={
            "file": (
                "oversized.txt",
                b"x" * (25 * 1024 * 1024 + 1),
                "text/plain"
            )
        }
    )

    assert oversized_response.status_code == 413
    assert oversized_response.json()["detail"] == (
        "File exceeds the maximum allowed size"
    )

    assert db_session.query(
        QuestionnaireAttachment
    ).count() == 0

    assert list(
        questionnaires_module.ATTACHMENT_STORAGE.iterdir()
    ) == []

def test_questionnaire_permissions(
    client,
    admin_user,
    reader_user,
    analyst_user,
    manager_user,
    questionnaire_payload,
    created_questionnaire,
    sample_attachment
):
    """Verify authentication and role-based access restrictions."""

    admin_headers = get_auth_headers(client, admin_user)
    reader_headers = get_auth_headers(client, reader_user)
    analyst_headers = get_auth_headers(client, analyst_user)
    manager_headers = get_auth_headers(client, manager_user)

    questionnaire_id = created_questionnaire["id"]
    endpoint = f"/questionnaires/{questionnaire_id}"

    upload_response = upload_test_attachment(
        client,
        admin_headers,
        questionnaire_id,
        sample_attachment
    )

    assert upload_response.status_code == 201

    attachment_id = upload_response.json()["id"]

    attachment_endpoint = (
        f"{endpoint}/attachments/{attachment_id}"
    )

    # Unauthenticated restrictions

    assert client.get("/questionnaires").status_code == 401

    assert client.post(
        "/questionnaires",
        json=questionnaire_payload
    ).status_code == 401

    # All authenticated roles can read and download

    for headers in [
        admin_headers,
        reader_headers,
        analyst_headers,
        manager_headers
    ]:
        assert client.get(
            "/questionnaires",
            headers=headers
        ).status_code == 200

        assert client.get(
            endpoint,
            headers=headers
        ).status_code == 200

        assert client.get(
            f"{endpoint}/attachments",
            headers=headers
        ).status_code == 200

        download_response = client.get(
            f"{attachment_endpoint}/download",
            headers=headers
        )

        assert download_response.status_code == 200
        assert download_response.content == (
            sample_attachment.read_bytes()
        )

    # Reader mutation restrictions

    reader_responses = [
        client.post(
            "/questionnaires",
            headers=reader_headers,
            json=questionnaire_payload
        ),
        client.patch(
            endpoint,
            headers=reader_headers,
            json={"client": "Unauthorized update"}
        ),
        client.patch(
            f"{endpoint}/status",
            headers=reader_headers,
            json={"status": "In Review"}
        ),
        client.patch(
            f"{endpoint}/assign",
            headers=reader_headers,
            json={"analyst_assigned_id": manager_user.id}
        ),
        upload_test_attachment(
            client,
            reader_headers,
            questionnaire_id,
            sample_attachment
        ),
        client.delete(
            attachment_endpoint,
            headers=reader_headers
        )
    ]

    for response in reader_responses:
        assert response.status_code == 403
        assert response.json()["detail"] == (
            "Insufficient permissions"
        )

    # Manager creation and reassignment

    manager_create = client.post(
        "/questionnaires",
        headers=manager_headers,
        json=questionnaire_payload
    )

    assert manager_create.status_code == 201

    manager_assign = client.patch(
        f"{endpoint}/assign",
        headers=manager_headers,
        json={"analyst_assigned_id": manager_user.id}
    )

    assert manager_assign.status_code == 200
    assert manager_assign.json()["analyst_assigned_id"] == (
        manager_user.id
    )

    # Analyst creation and cross-assignment updates

    analyst_create = client.post(
        "/questionnaires",
        headers=analyst_headers,
        json=questionnaire_payload
    )

    assert analyst_create.status_code == 201

    analyst_update = client.patch(
        endpoint,
        headers=analyst_headers,
        json={"questions": "Analyst updated questions."}
    )

    assert analyst_update.status_code == 200

    analyst_status = client.patch(
        f"{endpoint}/status",
        headers=analyst_headers,
        json={"status": "In Review"}
    )

    assert analyst_status.status_code == 200

    analyst_upload = upload_test_attachment(
        client,
        analyst_headers,
        questionnaire_id,
        sample_attachment
    )

    assert analyst_upload.status_code == 201
    assert analyst_upload.json()["uploaded_by_id"] == (
        analyst_user.id
    )

    # Analyst restricted operations

    analyst_assign = client.patch(
        f"{endpoint}/assign",
        headers=analyst_headers,
        json={"analyst_assigned_id": analyst_user.id}
    )

    assert analyst_assign.status_code == 403

    analyst_delete = client.delete(
        attachment_endpoint,
        headers=analyst_headers
    )

    assert analyst_delete.status_code == 403

    # Manager attachment management

    manager_upload = upload_test_attachment(
        client,
        manager_headers,
        questionnaire_id,
        sample_attachment
    )

    assert manager_upload.status_code == 201

    manager_delete = client.delete(
        attachment_endpoint,
        headers=manager_headers
    )

    assert manager_delete.status_code == 204
