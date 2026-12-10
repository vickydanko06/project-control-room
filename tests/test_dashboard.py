"""
Project Control Room - Dashboard Testing

Tests dashboard authentication, metric aggregation,
independent reporting periods, carryover logic,
employee task isolation, and priority-based task sorting.
"""

import os
import pytest

from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from datetime import datetime, timezone, timedelta

from backend.database import Base, get_db, enable_foreign_keys
from backend.models import (
    User,
    UserRole,
    Finding,
    FindingStatus,
    RiskLevel,
    Questionnaire,
    QuestionnaireStatus,
    Task,
    TaskStatus,
    TaskPriority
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

def test_dashboard_requires_authentication(client):
    """Verify unauthenticated users cannot access dashboard metrics."""

    response = client.get("/dashboard")

    assert response.status_code == 401

def test_empty_dashboard(client, admin_user):
    """Verify dashboard defaults and empty database metrics."""

    headers = get_auth_headers(client, admin_user)

    response = client.get(
        "/dashboard",
        headers=headers
    )

    assert response.status_code == 200

    data = response.json()

    assert data["findings_period"] == "all"
    assert data["questionnaires_period"] == "all"

    empty_metrics = {
        "total": 0,
        "open": 0,
        "closed": 0
    }

    assert data["findings"] == empty_metrics
    assert data["tasks"] == empty_metrics
    assert data["questionnaires"] == empty_metrics
    assert data["top_tasks"] == []

def create_test_finding(
    db,
    user_id,
    status=FindingStatus.OPEN,
    date_entered=None,
    date_closed=None,
    is_archived=False
):
    """Create a controlled finding for dashboard testing."""

    finding = Finding(
        topic="Dashboard test finding",
        client="Test Financial Services",
        remediation_deadline=datetime.now(timezone.utc) + timedelta(days=30),
        risk_level=RiskLevel.HIGH,
        response_by_id=user_id,
        status=status,
        date_entered=date_entered or datetime.now(timezone.utc),
        date_closed=date_closed,
        is_archived=is_archived
    )

    db.add(finding)
    db.commit()
    db.refresh(finding)

    return finding


def create_test_questionnaire(
    db,
    user_id,
    status=QuestionnaireStatus.NOT_STARTED,
    date_entered=None,
    date_completed=None
):
    """Create a controlled questionnaire for dashboard testing."""

    questionnaire = Questionnaire(
        client="Test Financial Services",
        line_of_business="Technology",
        application_in_scope="Access Management",
        deadline=datetime.now(timezone.utc) + timedelta(days=30),
        analyst_assigned_id=user_id,
        status=status,
        date_entered=date_entered or datetime.now(timezone.utc),
        date_completed=date_completed
    )

    db.add(questionnaire)
    db.commit()
    db.refresh(questionnaire)

    return questionnaire

def test_dashboard_finding_metrics(
    client, db_session, admin_user
):
    """Verify finding counts and archived exclusions."""

    headers = get_auth_headers(client, admin_user)

    create_test_finding(
        db_session, admin_user.id,
        status=FindingStatus.OPEN
    )

    create_test_finding(
        db_session, admin_user.id,
        status=FindingStatus.IN_PROGRESS
    )

    create_test_finding(
        db_session, admin_user.id,
        status=FindingStatus.PENDING_REVIEW
    )

    create_test_finding(
        db_session, admin_user.id,
        status=FindingStatus.CLOSED,
        date_closed=datetime.now(timezone.utc)
    )

    create_test_finding(
        db_session, admin_user.id,
        is_archived=True
    )

    response = client.get("/dashboard", headers=headers)

    assert response.status_code == 200

    assert response.json()["findings"] == {
        "total": 4,
        "open": 3,
        "closed": 1
    }

def test_dashboard_finding_periods(
    client, db_session, admin_user
):
    """Verify reporting periods and outstanding finding carryover."""

    headers = get_auth_headers(client, admin_user)

    now = datetime.now(timezone.utc)
    old_date = now - timedelta(days=400)

    # Outstanding finding from a previous year
    create_test_finding(
        db_session, admin_user.id,
        date_entered=old_date
    )

    # Older finding closed during the current period
    create_test_finding(
        db_session, admin_user.id,
        status=FindingStatus.CLOSED,
        date_entered=old_date,
        date_closed=now
    )

    # Finding closed outside the current year
    create_test_finding(
        db_session, admin_user.id,
        status=FindingStatus.CLOSED,
        date_entered=old_date - timedelta(days=30),
        date_closed=old_date
    )

    expected_metrics = {
        "all": {"total": 3, "open": 1, "closed": 2},
        "month": {"total": 2, "open": 1, "closed": 1},
        "quarter": {"total": 2, "open": 1, "closed": 1},
        "year": {"total": 2, "open": 1, "closed": 1}
    }

    for period, expected in expected_metrics.items():
        response = client.get(
            "/dashboard",
            headers=headers,
            params={"findings_period": period}
        )

        assert response.status_code == 200
        assert response.json()["findings"] == expected

def test_dashboard_questionnaire_metrics(
    client, db_session, admin_user
):
    """Verify questionnaire counts and reporting period carryover."""

    headers = get_auth_headers(client, admin_user)

    now = datetime.now(timezone.utc)
    old_date = now - timedelta(days=400)

    create_test_questionnaire(
        db_session, admin_user.id,
        status=QuestionnaireStatus.NOT_STARTED,
        date_entered=old_date
    )

    create_test_questionnaire(
        db_session, admin_user.id,
        status=QuestionnaireStatus.IN_PROGRESS
    )

    create_test_questionnaire(
        db_session, admin_user.id,
        status=QuestionnaireStatus.IN_REVIEW
    )

    create_test_questionnaire(
        db_session, admin_user.id,
        status=QuestionnaireStatus.COMPLETED,
        date_entered=old_date,
        date_completed=now
    )

    create_test_questionnaire(
        db_session, admin_user.id,
        status=QuestionnaireStatus.COMPLETED,
        date_entered=old_date - timedelta(days=30),
        date_completed=old_date
    )

    expected_metrics = {
        "all": {"total": 5, "open": 3, "closed": 2},
        "month": {"total": 4, "open": 3, "closed": 1},
        "quarter": {"total": 4, "open": 3, "closed": 1},
        "year": {"total": 4, "open": 3, "closed": 1}
    }

    for period, expected in expected_metrics.items():
        response = client.get(
            "/dashboard",
            headers=headers,
            params={"questionnaires_period": period}
        )

        assert response.status_code == 200
        assert response.json()["questionnaires"] == expected

def test_dashboard_independent_filters(
    client, db_session, admin_user
):
    """Verify independent reporting filters and invalid period rejection."""

    headers = get_auth_headers(client, admin_user)

    now = datetime.now(timezone.utc)
    old_date = now - timedelta(days=400)

    create_test_finding(
        db_session, admin_user.id,
        status=FindingStatus.CLOSED,
        date_entered=old_date - timedelta(days=30),
        date_closed=old_date
    )

    create_test_questionnaire(
        db_session, admin_user.id,
        status=QuestionnaireStatus.COMPLETED,
        date_entered=old_date - timedelta(days=30),
        date_completed=old_date
    )

    empty = {"total": 0, "open": 0, "closed": 0}
    closed = {"total": 1, "open": 0, "closed": 1}

    response = client.get(
        "/dashboard",
        headers=headers,
        params={
            "findings_period": "month",
            "questionnaires_period": "all"
        }
    )

    assert response.status_code == 200
    assert response.json()["findings"] == empty
    assert response.json()["questionnaires"] == closed

    response = client.get(
        "/dashboard",
        headers=headers,
        params={
            "findings_period": "all",
            "questionnaires_period": "month"
        }
    )

    assert response.status_code == 200
    assert response.json()["findings"] == closed
    assert response.json()["questionnaires"] == empty

    for parameter in [
        "findings_period",
        "questionnaires_period"
    ]:
        response = client.get(
            "/dashboard",
            headers=headers,
            params={parameter: "invalid"}
        )

        assert response.status_code == 422

def create_test_task(
    db,
    user_id,
    title,
    priority=TaskPriority.MEDIUM,
    status=TaskStatus.OPEN,
    due_date=None
):
    """Create a controlled task for dashboard testing."""

    task = Task(
        title=title,
        assigned_to_id=user_id,
        priority=priority,
        status=status,
        due_date=due_date or (
            datetime.now(timezone.utc) + timedelta(days=7)
        )
    )

    db.add(task)
    db.commit()
    db.refresh(task)

    return task

def test_dashboard_employee_isolation(
    client, db_session, admin_user,
    analyst_user, reader_user, manager_user
):
    """Verify personal task isolation and organization-wide metrics."""

    create_test_finding(db_session, admin_user.id)

    create_test_questionnaire(
        db_session, analyst_user.id
    )

    create_test_task(
        db_session, admin_user.id,
        title="Admin open task"
    )

    create_test_task(
        db_session, admin_user.id,
        title="Admin closed task",
        status=TaskStatus.CLOSED
    )

    create_test_task(
        db_session, analyst_user.id,
        title="Analyst task",
        status=TaskStatus.IN_PROGRESS
    )

    expected = [
        (admin_user, 2, 1, 1, ["Admin open task"]),
        (analyst_user, 1, 1, 0, ["Analyst task"]),
        (reader_user, 0, 0, 0, []),
        (manager_user, 0, 0, 0, [])
    ]

    for user, total, open_count, closed, titles in expected:

        headers = get_auth_headers(client, user)

        response = client.get(
            "/dashboard",
            headers=headers
        )

        assert response.status_code == 200

        data = response.json()

        assert data["tasks"] == {
            "total": total,
            "open": open_count,
            "closed": closed
        }

        assert data["findings"] == {
            "total": 1,
            "open": 1,
            "closed": 0
        }

        assert data["questionnaires"] == {
            "total": 1,
            "open": 1,
            "closed": 0
        }

        assert [
            task["title"] for task in data["top_tasks"]
        ] == titles

def test_dashboard_top_task_sorting(
    client, db_session, admin_user, analyst_user
):
    """Verify due date ordering, priority ranking and task limits."""

    headers = get_auth_headers(client, admin_user)

    now = datetime.now(timezone.utc)
    same_due_date = now + timedelta(days=2)

    priorities = [
        TaskPriority.VERY_LOW,
        TaskPriority.LOW,
        TaskPriority.MEDIUM,
        TaskPriority.HIGH,
        TaskPriority.CRITICAL
    ]

    for priority in priorities:
        create_test_task(
            db_session,
            admin_user.id,
            title=priority.value,
            priority=priority,
            due_date=same_due_date
        )

    create_test_task(
        db_session, admin_user.id,
        title="Overdue task",
        priority=TaskPriority.LOW,
        due_date=now - timedelta(days=2)
    )

    create_test_task(
        db_session, admin_user.id,
        title="Closed task",
        priority=TaskPriority.CRITICAL,
        status=TaskStatus.CLOSED,
        due_date=now - timedelta(days=5)
    )

    create_test_task(
        db_session, analyst_user.id,
        title="Other employee task",
        priority=TaskPriority.CRITICAL,
        due_date=now - timedelta(days=10)
    )

    response = client.get(
        "/dashboard",
        headers=headers
    )

    assert response.status_code == 200

    data = response.json()

    assert data["tasks"] == {
        "total": 7,
        "open": 6,
        "closed": 1
    }

    assert len(data["top_tasks"]) == 5

    assert [
        task["title"] for task in data["top_tasks"]
    ] == [
        "Overdue task",
        "Critical",
        "High",
        "Medium",
        "Low"
    ]
