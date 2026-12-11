
"""
Project Control Room - Authentication and Authorization Testing

Tests employee authentication, account registration,
and role-based access control.
"""

import os
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db, enable_foreign_keys
from backend.models import User, UserRole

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


def test_login_success(client, admin_user):
    """Verify that an administrator can successfully authenticate."""
    response = client.post(
        "/auth/login",
        json={
            "email": admin_user.email,
            "password": "TestPassword123!"
        }
    )

    assert response.status_code == 200
    assert response.json()["access_token"]
    assert response.json()["token_type"] == "bearer"


def test_login_invalid_password(client, admin_user):
    """Verify that an incorrect password prevents login."""
    response = client.post(
        "/auth/login",
        json={
            "email": admin_user.email,
            "password": "IncorrectPassword123!"
        }
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_login_unknown_email(client):
    """Verify that an unknown email address prevents login."""
    response = client.post(
        "/auth/login",
        json={
            "email": "unknown@example.com",
            "password": "IncorrectPassword123!"
        }
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_register_success(client, admin_user):
    """Verify that an administrator can register a new employee."""
    login_response = client.post(
        "/auth/login",
        json={
            "email": admin_user.email,
            "password": "TestPassword123!"
        }
    )

    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    response = client.post(
        "/auth/register",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "first_name": "New",
            "last_name": "Employee",
            "email": "new@example.com",
            "password": "TestPassword123!"
        }
    )

    assert response.status_code == 201
    assert response.json()["email"] == "new@example.com"
    assert response.json()["role"] == "reader"
    assert response.json()["is_active"] == True
    assert "password" not in response.json()
    assert "password_hash" not in response.json()


def test_register_duplicate_email(client, admin_user):
    """Verify that registration rejects an existing email address."""
    login_response = client.post(
        "/auth/login",
        json={
            "email": admin_user.email,
            "password": "TestPassword123!"
        }
    )

    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    response = client.post(
        "/auth/register",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "first_name": "Duplicate",
            "last_name": "Employee",
            "email": admin_user.email,
            "password": "TestPassword123!"
        }
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "An account with this email already exists"


def test_register_unauthenticated(client):
    """Verify that an unauthenticated user cannot register an employee."""
    response = client.post(
        "/auth/register",
        json={
            "first_name": "New",
            "last_name": "Employee",
            "email": "new@example.com",
            "password": "TestPassword123!"
        }
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication Required"

def test_register_reader_forbidden(client, reader_user):
    """Verify that a reader cannot register a new employee."""
    login_response = client.post(
        "/auth/login",
        json={
            "email": reader_user.email,
            "password": "TestPassword123!"
        }
    )

    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    response = client.post(
            "/auth/register",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "first_name": "New",
                "last_name": "Employee",
                "email": "new@example.com",
                "password": "TestPassword123!"
            }
        )

    assert response.status_code == 403
    assert response.json()["detail"] == "Insufficient permissions"

def test_register_invalid_token(client):
    """Testing an invalid token"""
    response = client.post(
            "/auth/register",
            headers={"Authorization": "Bearer invalid-test-token"},
            json={
                "first_name": "New",
                "last_name": "Employee",
                "email": "new@example.com",
                "password": "TestPassword123!"
            }
        )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired token"

def test_login_inactive_user(client, reader_user, db_session):
    """Testing for an inactive employee login"""
    reader_user.is_active = False
    db_session.commit()
    login_response = client.post(
            "/auth/login",
            json={
                "email": reader_user.email,
                "password": "TestPassword123!"
            }
        )
    assert login_response.status_code == 403
    assert login_response.json()["detail"] == "Account is inactive"

def test_inactive_user_token(client, reader_user, db_session):
    """Verify that an inactive employee cannot use a previously issued JWT."""
    login_response = client.post(
        "/auth/login",
        json={
            "email": reader_user.email,
            "password": "TestPassword123!"
        }
    )

    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    reader_user.is_active = False
    db_session.commit()

    response = client.post(
        "/auth/register",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "first_name": "New",
            "last_name": "Employee",
            "email": "new@example.com",
            "password": "TestPassword123!"
        }
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Account is inactive"

@pytest.mark.parametrize(
    "user_fixture, expected_role",
    [
        ("admin_user", "admin"),
        ("reader_user", "reader")
    ]
)
def test_employee_profile_success(
    client, request, user_fixture, expected_role
):
    """Verify authenticated employees receive their own profile."""
    user = request.getfixturevalue(user_fixture)

    login_response = client.post(
        "/auth/login",
        json={
            "email": user.email,
            "password": "TestPassword123!"
        }
    )

    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200

    profile = response.json()

    assert profile["id"] == user.id
    assert profile["first_name"] == user.first_name
    assert profile["last_name"] == user.last_name
    assert profile["email"] == user.email
    assert profile["role"] == expected_role
    assert profile["is_active"] is True
    assert profile["last_login"] is not None
    assert "password" not in profile
    assert "password_hash" not in profile

def test_employee_profile_unauthenticated(client):
    """Verify unauthenticated employees cannot retrieve a profile."""
    response = client.get("/auth/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication Required"

def test_employee_profile_invalid_token(client):
    """Verify an invalid JWT cannot retrieve an employee profile."""
    response = client.get(
        "/auth/me",
        headers={"Authorization": "Bearer invalid-test-token"}
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired token"
    
    