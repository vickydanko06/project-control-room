"""
Project Control Room - Database Configuration

Configures database connectivity, session management,
and the declarative base for database models.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = "sqlite:///./data/control_room.db"

#Configure the SQLite database engine for FastAPI requests
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
#Create SessionLocal
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass


def get_db():
    """Provides a DB session per request lifecycle."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
     