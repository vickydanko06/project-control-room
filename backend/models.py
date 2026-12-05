"""
Project Control Room - Database Models

Defines the database models, table structures,
relationships, and constraints for Project Control Room.
"""

import enum
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import String, Integer, DateTime, Enum, Boolean, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base

# ====== Enum Class Definitions ======

class UserRole(str, enum.Enum):
    """Defines the available user roles within Control Room."""

    READER = "reader"
    ANALYST = "analyst"
    MANAGER = "manager"
    ADMIN = "admin"

class FindingStatus(str, enum.Enum):
    """Defines the available statuses(findings) for the Control Room"""

    OPEN = "Open"
    IN_PROGRESS = "In Progress"
    PENDING_REVIEW = "Pending Review"
    CLOSED = "Closed"

class RiskLevel(str, enum.Enum):
    """Defines the available Risk levels for the Control Room"""

    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"

class QuestionnaireStatus(str, enum.Enum):
    """Defines the available questionnaire statuses."""

    NOT_STARTED = "Not Started"
    IN_PROGRESS = "In Progress"
    IN_REVIEW = "In Review"
    COMPLETED = "Completed"

class TaskStatus(str, enum.Enum):
    """Defines the available Task statuses."""
    OPEN = "Open"
    IN_PROGRESS = "In Progress"
    CLOSED = "Closed"

class TaskPriority(str, enum.Enum):
    """Defines the available Task priority."""
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    VERY_LOW = "Very Low"

class DocumentFileType(str, enum.Enum):
    """Defines the available Document file types."""

    PDF ="pdf"
    TXT = "txt"
    DOCX ="docx"
    DOC = "doc"
    XLS = "xls"
    XLSX = "xlsx"
    PPT = "ppt"
    PPTX = "pptx"
    PNG = "png"
    JPG = "jpg"

class IndexingStatus(str, enum.Enum):
    """Defines the Indexing Status."""
    PENDING = "Pending"
    PROCESSING = "Processing"
    INDEXED = "Indexed"
    FAILED = "Failed"
    UNSUPPORTED = "Unsupported"
    ARCHIVED = "Archived"


# ====== Database Models ======
class User(Base):
    """Represents a registered Control Room user."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index = True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
    Enum(UserRole), nullable=False, default=UserRole.READER)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    business_unit: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    group: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    job_title: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime,nullable=True, default=None)

    # Relationships
    tasks: Mapped[list["Task"]] = relationship(back_populates="assigned_user")
    uploaded_documents: Mapped[list["Document"]] = relationship(back_populates="uploaded_by")
    assigned_questionnaires: Mapped[list["Questionnaire"]] = relationship(back_populates="assigned_analyst")
    uploaded_attachments: Mapped[list["QuestionnaireAttachment"]] = relationship(back_populates="uploaded_by")
    managed_findings: Mapped[list["Finding"]] = relationship(back_populates="project_manager", foreign_keys="Finding.pm_assigned_id")
    assigned_findings: Mapped[list["Finding"]] = relationship(back_populates="assigned_user", foreign_keys="Finding.assigned_to_id")
    response_findings: Mapped[list["Finding"]] = relationship(back_populates="responder", foreign_keys="Finding.response_by_id")

class Finding(Base):
    """Represents an audit finding within Control Room."""

    __tablename__ = "findings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date_entered: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    client: Mapped[Optional[str]] = mapped_column(String(255), nullable = True)
    remediation_deadline: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    topic: Mapped[str] = mapped_column(String(255), nullable=False)
    pm_assigned_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    assigned_to_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    status: Mapped[FindingStatus] = mapped_column(Enum(FindingStatus), nullable=False, default=FindingStatus.OPEN)
    group: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    business_unit: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    risk_level: Mapped[RiskLevel] = mapped_column(Enum(RiskLevel), nullable=False)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    response_by_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    date_closed: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    #Relationships
    tasks: Mapped[list["Task"]] = relationship(back_populates="finding")
    project_manager: Mapped[Optional["User"]] = relationship(back_populates="managed_findings",foreign_keys=[pm_assigned_id])
    assigned_user: Mapped[Optional["User"]] = relationship(back_populates="assigned_findings", foreign_keys=[assigned_to_id])
    responder: Mapped["User"] = relationship(back_populates="response_findings", foreign_keys=[response_by_id])
class Questionnaire(Base):
    """Represents a client questionnaire within Control Room."""

    __tablename__ = "questionnaires"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    client: Mapped[str] = mapped_column(String(255), nullable = False)
    line_of_business: Mapped[str] = mapped_column(String(100), nullable=False)
    application_in_scope: Mapped[str] = mapped_column(String(255), nullable=False)
    deadline: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    questions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    analyst_assigned_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    status: Mapped[QuestionnaireStatus] = mapped_column(Enum(QuestionnaireStatus), nullable=False, default=QuestionnaireStatus.NOT_STARTED)
    date_entered: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    date_completed: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    #Relationships
    assigned_analyst: Mapped["User"] = relationship(back_populates="assigned_questionnaires")
    tasks: Mapped[list["Task"]] = relationship(back_populates="questionnaire")
    attachments: Mapped[list["QuestionnaireAttachment"]] = relationship(back_populates="questionnaire")

class Task(Base):
    """Represents an individual user task within Control Room."""

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable = False)
    status: Mapped[TaskStatus] = mapped_column(Enum(TaskStatus), nullable=False, default=TaskStatus.OPEN)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    questionnaire_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("questionnaires.id"), nullable=True)
    finding_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("findings.id"), nullable=True)
    assigned_to_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    priority: Mapped[TaskPriority] = mapped_column(Enum(TaskPriority), nullable=False)
    due_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    # Relationships
    assigned_user: Mapped["User"] = relationship(back_populates="tasks")
    finding: Mapped[Optional["Finding"]] = relationship(back_populates="tasks")
    questionnaire: Mapped[Optional["Questionnaire"]] = relationship(back_populates="tasks")

class Document(Base):
    """Represents a document within Control Room."""

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable = False)
    file_name: Mapped[str] = mapped_column(String(255), nullable = False)
    file_path: Mapped[str] = mapped_column(String(1024), nullable = False)
    version: Mapped[str] = mapped_column(String(50), nullable = False)
    file_type: Mapped[DocumentFileType] = mapped_column(Enum(DocumentFileType), nullable=False)
    date_published: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    date_uploaded: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    uploaded_by_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    indexing_status: Mapped[IndexingStatus] = mapped_column(Enum(IndexingStatus), nullable=False, default=IndexingStatus.PENDING)

    #Relationships
    uploaded_by: Mapped["User"] = relationship(back_populates="uploaded_documents")

class QuestionnaireAttachment(Base):
    """Represents a file attached to a client questionnaire."""

    __tablename__ = "questionnaire_attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    questionnaire_id: Mapped[int] = mapped_column(Integer, ForeignKey("questionnaires.id"), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable = False)
    file_type: Mapped[DocumentFileType] = mapped_column(Enum(DocumentFileType), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1024), nullable = False)
    uploaded_by_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    #Relationship
    uploaded_by: Mapped["User"] = relationship(back_populates="uploaded_attachments")
    questionnaire: Mapped["Questionnaire"] = relationship(back_populates="attachments")

