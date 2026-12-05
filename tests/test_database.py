"""
Project Control Room - Database Testing

Validates database functionality, including record creation,
data integrity, default values, and model relationships.
"""
from datetime import datetime, timezone

import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError

from backend.database import Base, enable_foreign_keys
from backend.models import User, UserRole, Task, TaskPriority

@pytest.fixture
def db_session():
    """Provides an isolated database session for testing."""
    test_engine = create_engine("sqlite:///:memory:")
    event.listen(test_engine,"connect",enable_foreign_keys)
    Base.metadata.create_all(test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        test_engine.dispose()

def test_create_user(db_session):
    """Validates user creation and persistence in the database."""
    test_user = User(first_name = "Test", last_name = "User", email = "test@example.com",password_hash = "fake_test_hash")
    db_session.add(test_user)
    db_session.commit()
    saved_user = db_session.query(User).filter_by(email="test@example.com").first()

    assert saved_user is not None
    assert saved_user.id is not None
    assert saved_user.first_name =="Test"
    assert saved_user.last_name =="User"
    assert saved_user.email =="test@example.com"

def test_user_defaults(db_session):
    """Validates default field values for newly created users."""
    test_user2 = User(first_name = "Default", last_name = "User", email = "default@example.com",password_hash = "fake_test_hash")
    db_session.add(test_user2)
    db_session.commit()
    saved_user = db_session.query(User).filter_by(email="default@example.com").first()

    assert saved_user is not None
    assert saved_user.role is UserRole.READER
    assert saved_user.is_active is True
    assert saved_user.created_at is not None
    assert saved_user.last_login is None

def test_unique_user_email(db_session):
    """Validates duplicate emails can not be registered in the database"""
    test_user3A= User(first_name = "First", last_name = "User", email = "duplicate@example.com",password_hash = "fake_test_hash")
    db_session.add(test_user3A)
    db_session.commit()
    test_user3B= User(first_name = "Second", last_name = "User", email = "duplicate@example.com",password_hash = "fake_test_hash")
    db_session.add(test_user3B)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()

def test_user_required_fields(db_session):
    """Validates required fields are included and rejects a user missing a required field"""
    test_user4= User(first_name = "Required", last_name = "User", password_hash = "fake_test_hash")
    db_session.add(test_user4)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()    

def test_task_invalid_foreign_key(db_session):
    """Validates the foreign key enforcement functionality"""
    test_task5= Task(title = "Invalid Assignment", assigned_to_id = 9999, priority = TaskPriority.HIGH, due_date = datetime.now(timezone.utc))
    db_session.add(test_task5)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()     

def test_user_task_relationship(db_session):
    """Validates that a task can be assigned to a user"""
    test_user6= User(first_name = "Relationship", last_name = "User",email = "relationship@example.com", password_hash = "fake_test_hash")
    db_session.add(test_user6)
    db_session.commit()
    test_task6= Task(title = "Relationship Test", assigned_to_id = test_user6.id, priority = TaskPriority.HIGH, due_date = datetime.now(timezone.utc))
    db_session.add(test_task6)
    db_session.commit()

    assert test_task6.id is not None
    assert test_task6.assigned_to_id == test_user6.id
    assert test_task6.assigned_user == test_user6
    assert test_task6 in test_user6.tasks


    
    
    

