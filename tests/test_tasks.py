"""
Project Control Room - Tasks Testing

Tests task creation, retrieval, filtering, updates,
relationship validation, priority management, status
management, deletion, and ownership restrictions.
"""
import os
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db, enable_foreign_keys
from backend.models import User, UserRole, Finding, Task, Questionnaire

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
def task_payload():
    """Provide valid task creation data."""

    return {
        "title":"Test access review task",
        "description":"Review audit documentation",
        "questionnaire_id": None,
        "finding_id":None,
        "priority":"High",
        "due_date":"2027-01-15T00:00:00"
    }

def test_create_task_success(client, admin_user, task_payload):
    """Verify task creation, default values and automatic ownership."""

    headers = get_auth_headers(client, admin_user)

    response = client.post(
        "/tasks",
        headers=headers,
        json=task_payload
    )

    assert response.status_code == 201

    data = response.json()

    assert data["id"] is not None
    assert data["title"] == "Test access review task"
    assert data["status"] == "Open"
    assert data["priority"] == "High"
    assert data["assigned_to_id"] == admin_user.id
    assert data["created_at"] is not None
    assert data["finding_id"] is None
    assert data["questionnaire_id"] is None

def test_create_task_invalid_relationships(client, admin_user, task_payload):
    """Verify that tasks cannot reference nonexistent records."""

    headers = get_auth_headers(client, admin_user)

    task_payload["finding_id"] = 99999
    
    finding_response = client.post(
        "/tasks",
        headers=headers,
        json=task_payload
    )

    assert finding_response.status_code == 404
    assert finding_response.json()["detail"] =="Finding not found"

    task_payload["finding_id"] = None
    task_payload["questionnaire_id"] = 99999

        
    questionnaire_response = client.post(
        "/tasks",
        headers=headers,
        json=task_payload
    )

    assert questionnaire_response.status_code == 404
    assert questionnaire_response.json()["detail"] =="Questionnaire not found"