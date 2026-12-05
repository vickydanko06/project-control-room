"""
Project Control Room - Database Configuration

Configures database connectivity, session management,
and the declarative base for database models.
"""
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATA_DIR = Path("data")
DATA_DIR.mkdir(parents=True,exist_ok=True)
DATABASE_URL = "sqlite:///./data/control_room.db"

#Configure the SQLite database engine for FastAPI requests
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

#Configure event listener
@event.listens_for(engine, "connect")
def enable_foreign_keys(dbapi_connection, connection_record):
    """Enable foreign key enforcement for SQLite connections."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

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

def init_db():
    """Provides the initialization and creation of the database tables"""
    from backend import models
    Base.metadata.create_all(engine)