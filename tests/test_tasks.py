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

def test_get_my_tasks(client, admin_user, task_payload):
    """Verify task retrieval, filtering and due date sorting."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/tasks",
        headers=headers,
        json=task_payload
    )

    assert create_response.status_code == 201

    second_payload = {
        **task_payload,
        "title": "Earlier review task",
        "priority": "Low",
        "due_date": "2027-01-10T00:00:00"
    }

    second_response = client.post(
        "/tasks",
        headers=headers,
        json=second_payload
    )

    assert second_response.status_code == 201

    response = client.get("/tasks/me",headers=headers)
    assert response.status_code == 200
    assert len(response.json()) ==2
    assert response.json()[0]["title"] =="Earlier review task"

    high_response = client.get("/tasks/me",headers=headers, params={"priority":"High"})
    assert high_response.status_code == 200
    assert len(high_response.json()) == 1
    assert high_response.json()[0]["title"]=="Test access review task"

    low_response = client.get("/tasks/me",headers=headers,params={"priority":"Low"})
    assert low_response.status_code ==200
    assert len(low_response.json()) ==1
    assert low_response.json()[0]["title"]=="Earlier review task"

def test_get_individual_task(client, admin_user, task_payload):
    """Verify that an employee can retrieve an individual task."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/tasks",
        headers=headers,
        json=task_payload
    )

    assert create_response.status_code == 201

    task_id = create_response.json()["id"]

    response = client.get(f"/tasks/{task_id}",headers=headers)
    assert response.status_code == 200
    assert response.json()["id"] == task_id
    assert response.json()["title"] == "Test access review task"

    invalid_response = client.get("/tasks/99999",headers=headers)
    assert invalid_response.status_code == 404
    assert invalid_response.json()["detail"] == "Task not found"

def test_update_task(client, admin_user, task_payload):
    """Verify that partial updates preserve unchanged task fields."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/tasks",
        headers=headers,
        json=task_payload
    )

    assert create_response.status_code == 201

    task_id = create_response.json()["id"]

    response = client.patch(f"/tasks/{task_id}",headers=headers,json={"title":"Updated review task"})
    assert response.status_code == 200
    assert response.json()["title"] == "Updated review task"
    assert response.json()["description"] == "Review audit documentation"
    assert response.json()["priority"] == "High"
    assert response.json()["status"] =="Open"
    assert response.json()["assigned_to_id"] == admin_user.id

def test_update_task_null_required_fields(client, admin_user, task_payload):
    """Verify that required task fields cannot be set to null."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/tasks",
        headers=headers,
        json=task_payload
    )

    assert create_response.status_code == 201

    task_id = create_response.json()["id"]

    title_response=client.patch(f"/tasks/{task_id}",headers=headers,json={"title":None})
    assert title_response.status_code == 422
    assert title_response.json()["detail"] == "title cannot be null"

    due_date_response = client.patch(f"/tasks/{task_id}",headers=headers, json={"due_date":None})
    assert due_date_response.status_code == 422
    assert due_date_response.json()["detail"] == "due_date cannot be null"

def test_update_task_priority_and_status(client, admin_user, task_payload):
    """Verify that task priority and status can be updated."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/tasks",
        headers=headers,
        json=task_payload
    )

    assert create_response.status_code == 201

    task_id = create_response.json()["id"]

    priority_response = client.patch(f"/tasks/{task_id}/priority",headers=headers,json={"priority":"Critical"})
    assert priority_response.status_code == 200
    assert priority_response.json()["priority"] == "Critical"

    status_response = client.patch(f"/tasks/{task_id}/status", headers=headers, json={"status":"Closed"})
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "Closed"
    assert status_response.json()["priority"] == "Critical"

def test_delete_task(client, admin_user, task_payload):
    """Verify that a task can be permanently deleted."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/tasks",
        headers=headers,
        json=task_payload
    )

    assert create_response.status_code == 201

    task_id = create_response.json()["id"]

    delete_response = client.delete(f"/tasks/{task_id}",headers=headers)
    assert delete_response.status_code == 204

    get_response = client.get(f"/tasks/{task_id}",headers=headers)
    assert get_response.status_code == 404
    assert get_response.json()["detail"] == "Task not found"

def test_task_access_permissions(client, reader_user, task_payload):
    """Verify authentication requirements and reader restrictions."""

    reader_headers = get_auth_headers(client, reader_user)

    unauth_response = client.get("/tasks/me")
    assert unauth_response.status_code == 401
    assert unauth_response.json()["detail"] == "Authentication Required"

    read_response = client.get("/tasks/me",headers=reader_headers)
    assert read_response.status_code == 200
    assert read_response.json() == []

    create_response = client.post("/tasks",headers=reader_headers,json=task_payload)
    assert create_response.status_code == 403
    assert create_response.json()["detail"] == "Insufficient permissions"

def test_task_ownership_security(client, admin_user, analyst_user, task_payload):
    """Verify that employees cannot access or modify another employee's tasks."""

    admin_headers = get_auth_headers(client, admin_user)
    analyst_headers = get_auth_headers(client, analyst_user)

    create_response = client.post(
        "/tasks",
        headers=analyst_headers,
        json=task_payload
    )

    assert create_response.status_code == 201

    task_id = create_response.json()["id"]

    assert create_response.json()["assigned_to_id"] == analyst_user.id

    list_response = client.get("/tasks/me",headers=admin_headers)
    assert list_response.status_code == 200
    assert list_response.json() == []
    read_response = client.get(f"/tasks/{task_id}",headers=admin_headers)
    assert read_response.status_code == 404
    assert read_response.json()["detail"] =="Task not found"
    update_response = client.patch(f"/tasks/{task_id}",headers=admin_headers,json={"title":"Unauthorized update"})
    assert update_response.status_code == 404
    assert update_response.json()["detail"] =="Task not found"
    priority_response = client.patch(f"/tasks/{task_id}/priority",headers=admin_headers,json={"priority":"Low"})
    assert priority_response.status_code == 404
    assert priority_response.json()["detail"] =="Task not found"
    status_response = client.patch(f"/tasks/{task_id}/status",headers=admin_headers,json={"status":"Closed"})
    assert status_response.status_code == 404
    assert status_response.json()["detail"] =="Task not found"
    delete_response = client.delete(f"/tasks/{task_id}",headers=admin_headers)
    assert delete_response.status_code == 404
    assert delete_response.json()["detail"] =="Task not found"

    owner_response = client.get(f"/tasks/{task_id}",headers=analyst_headers)
    assert owner_response.status_code == 200
    assert owner_response.json()["title"] == "Test access review task"
    assert owner_response.json()["priority"] == "High"
    assert owner_response.json()["status"] == "Open"
    assert owner_response.json()["assigned_to_id"] == analyst_user.id

def test_update_task_invalid_relationships(client, admin_user, task_payload):
    """Verify that task updates reject nonexistent relationships."""

    headers = get_auth_headers(client, admin_user)

    create_response = client.post(
        "/tasks",
        headers=headers,
        json=task_payload
    )

    assert create_response.status_code == 201

    task_id = create_response.json()["id"]

    finding_response = client.patch(f"/tasks/{task_id}",headers=headers, json={"finding_id":99999})
    assert finding_response.status_code == 404
    assert finding_response.json()["detail"] == "Finding not found"

    questionnaire_response = client.patch(f"/tasks/{task_id}",headers=headers,json={"questionnaire_id":99999})
    assert questionnaire_response.status_code == 404
    assert questionnaire_response.json()["detail"] == "Questionnaire not found"

 