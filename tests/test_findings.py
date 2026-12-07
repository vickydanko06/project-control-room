"""
Project Control Room - Findings Testing

Tests finding creation, retrieval, filtering, updates,
employee assignments, status management, archiving,
and role-based access control.
"""

import os
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db, enable_foreign_keys
from backend.models import User, UserRole, Finding

os.environ.setdefault(
    "SECRET_KEY", "control-room-test-only-secret-key"
)

from backend.security import hash_password
from backend.main import app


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
def client(db_session):
    """Provide a FastAPI client using the isolated test database."""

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
def finding_payload(admin_user, reader_user):
    """Provide valid finding creation data."""

    return {
        "client": "Test Financial Services",
        "remediation_deadline": "2027-01-31T00:00:00",
        "topic": "Access Control Review",
        "pm_assigned_id": admin_user.id,
        "assigned_to_id": reader_user.id,
        "group": "IT Audit",
        "business_unit": "Technology Risk",
        "risk_level": "High",
        "details": "Quarterly access review was not completed.",
        "response_by_id": admin_user.id
    }

def test_create_finding_sucess(client, admin_user, finding_payload):
    """Verify that a finding is created with the correct default value"""

    headers=get_auth_headers(client, admin_user)

    response = client.post("/findings", headers=headers,json=finding_payload)

    assert response.status_code == 201

    data = response.json()

    assert data["id"] is not None
    assert data["topic"] == "Access Control Review"
    assert data["status"] == "Open"
    assert data["risk_level"] == "High"
    assert data["date_entered"] is not None
    assert data["date_closed"] is None
    assert data["is_archived"] is False

def test_create_finding_invalid_employee(client, admin_user, finding_payload):
    """Verify that finding creation rejects nonexistent employees."""

    headers = get_auth_headers(client, admin_user)

    finding_payload["assigned_to_id"] = 99999

    response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Assigned employee not found"

def test_get_findings(client, admin_user, finding_payload):
    """Verify that findings can be retrieved and filtered."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    response = client.get("/findings", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["topic"] == "Access Control Review"

    high_response = client.get("/findings",headers=headers,params={"risk_level":"High"})
    assert high_response.status_code ==200
    high = high_response.json()
    assert len(high) == 1

    low_response = client.get("/findings",headers=headers,params={"risk_level":"Low"})
    assert low_response.status_code ==200
    low = low_response.json()
    assert len(low) == 0

def test_get_individual_finding(client, admin_user, finding_payload):
    """Verify that an individual finding can be retrieved by ID."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    finding_id = create_response.json()["id"]

    response =client.get(f"/findings/{finding_id}",headers = headers)
    assert response.status_code == 200
    assert response.json()["id"] ==finding_id
    assert response.json()["topic"] =="Access Control Review"

    invalid_response = client.get(
    "/findings/99999",
    headers=headers
)

    assert invalid_response.status_code == 404
    assert invalid_response.json()["detail"] == "Finding not found"

def test_update_finding(client, admin_user, finding_payload):
    """Verify that partial updates preserve unchanged fields."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    finding_id = create_response.json()["id"]

    response = client.patch(f"/findings/{finding_id}",headers=headers,json ={"topic": "Updated Access Control Review"})

    assert response.status_code == 200
    assert response.json()["topic"] == "Updated Access Control Review"
    assert response.json()["risk_level"] == "High"
    assert response.json()["client"] == "Test Financial Services"
    assert response.json()["status"] == "Open"

def test_update_finding_null_required_field(client, admin_user, finding_payload):
    """Verify that required finding fields cannot be set to null."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    finding_id = create_response.json()["id"]

    response = client.patch(f"/findings/{finding_id}",headers=headers,json={"topic":None})

    assert response.status_code == 422
    assert response.json()["detail"] =="topic cannot be null"

def test_assign_finding(client, admin_user, reader_user, finding_payload):
    """Verify that employee assignments can be updated."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    finding_id = create_response.json()["id"]

    response = client.patch(f"/findings/{finding_id}/assign",headers=headers,json={"assigned_to_id":admin_user.id ,"response_by_id":reader_user.id})

    assert response.status_code == 200
    assert response.json()["assigned_to_id"] == admin_user.id
    assert response.json()["response_by_id"] == reader_user.id
    assert response.json()["pm_assigned_id"] ==admin_user.id

def test_clear_optional_assignment(client, admin_user, finding_payload):
    """Verify that optional employee assignments can be cleared."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    finding_id = create_response.json()["id"]

    response = client.patch(f"/findings/{finding_id}/assign",headers=headers, json={"assigned_to_id":None})

    assert response.status_code == 200
    assert response.json()["assigned_to_id"]  is None
    assert response.json()["response_by_id"] == admin_user.id
    assert response.json()["pm_assigned_id"] == admin_user.id

def test_assign_finding_null_response_owner(client, admin_user, finding_payload):
    """Verify that a required response owner cannot be removed."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    finding_id = create_response.json()["id"]

    response = client.patch(f"/findings/{finding_id}/assign",headers=headers,json={"response_by_id":None})

    assert response.status_code == 422
    assert response.json()["detail"] =="response_by_id cannot be null"

def test_finding_status_lifecycle(client, admin_user, finding_payload):
    """Verify closing date behavior throughout finding status changes."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    finding_id = create_response.json()["id"]

    close_response = client.patch(f"/findings/{finding_id}/status", headers=headers, json={"status":"Closed"})
    assert close_response.status_code == 200
    assert close_response.json()["status"] == "Closed"
    original_date_closed = close_response.json()["date_closed"]
    assert original_date_closed is not None
    repeat_response = client.patch(f"/findings/{finding_id}/status", headers=headers, json={"status":"Closed"})
    assert repeat_response.status_code == 200
    assert repeat_response.json()["status"] == "Closed"
    assert repeat_response.json()["date_closed"] == original_date_closed
    reopen_response = client.patch(f"/findings/{finding_id}/status", headers=headers, json={"status":"Open"})
    assert reopen_response.status_code == 200
    assert reopen_response.json()["status"] == "Open"
    assert reopen_response.json()["date_closed"] is None

def test_archive_finding(client, admin_user, finding_payload):
    """Verify that archived findings are excluded from default results."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    finding_id = create_response.json()["id"]

    archive_response = client.patch(f"/findings/{finding_id}/archive",headers=headers)
    assert archive_response.status_code == 200
    assert archive_response.json()["is_archived"] is True
    response = client.get("/findings", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) == 0
    archived_response = client.get(f"/findings",headers=headers, params ={"include_archived": True})
    assert archived_response.status_code == 200
    assert len(archived_response.json()) == 1
    assert archived_response.json()[0]["is_archived"] is True

def test_findings_unauthenticated(client):
    """Verify that unauthenticated employees cannot access findings."""

    response = client.get("/findings")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication Required"

def test_reader_permissions(client, admin_user, reader_user, finding_payload):
    """Verify that readers can view but cannot modify findings."""

    admin_headers = get_auth_headers(client, admin_user)
    reader_headers = get_auth_headers(client, reader_user)

    create_response = client.post(
        "/findings",
        headers=admin_headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    finding_id = create_response.json()["id"]

    read_response = client.get("/findings",headers=reader_headers)
    assert read_response.status_code == 200
    update_response = client.patch(f"/findings/{finding_id}",headers=reader_headers, json={"topic":"unauthorized update"})
    assert update_response.status_code == 403
    assert update_response.json()["detail"] == "Insufficient permissions"
    archive_response = client.patch(f"/findings/{finding_id}/archive",headers=reader_headers)
    assert archive_response.status_code == 403
    assert archive_response.json()["detail"] == "Insufficient permissions"

def test_analyst_permissions(client, analyst_user, finding_payload):
    """Verify that analysts can create and update but cannot archive findings."""

    headers = get_auth_headers(client, analyst_user)

    create_response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    finding_id = create_response.json()["id"]

    update_response = client.patch(f"/findings/{finding_id}",headers=headers, json={"topic": "Analyst updated finding"})
    assert update_response.status_code == 200
    assert update_response.json()["topic"] =="Analyst updated finding"
    archive_response = client.patch(f"/findings/{finding_id}/archive",headers=headers)
    assert archive_response.status_code == 403
    assert archive_response.json()["detail"] =="Insufficient permissions"

def test_manager_permissions(client, manager_user, finding_payload):
    """Verify that managers can create, update and archive findings."""

    headers = get_auth_headers(client, manager_user)

    create_response = client.post(
        "/findings",
        headers=headers,
        json=finding_payload
    )

    assert create_response.status_code == 201

    finding_id = create_response.json()["id"]

    update_response = client.patch(f"/findings/{finding_id}",headers=headers,json={"topic":"Manager updated finding"})
    assert update_response.status_code == 200
    assert update_response.json()["topic"] =="Manager updated finding"
    archive_response = client.patch(f"/findings/{finding_id}/archive",headers=headers)
    assert archive_response.status_code == 200
    assert archive_response.json()["is_archived"] is True


        