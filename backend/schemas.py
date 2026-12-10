"""
Project Control Room - API Schemas

API Schemas 
"""

from pydantic import BaseModel, EmailStr, Field, ConfigDict
from datetime import datetime
from typing import Optional
from enum import Enum

from backend.models import UserRole, FindingStatus, RiskLevel, TaskPriority, TaskStatus, DocumentFileType, IndexingStatus, QuestionnaireStatus

class UserCreate(BaseModel):
    """Validate incoming requests for new user accounts."""
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=12)
    business_unit: Optional[str] = Field(default=None,max_length=100)
    group: Optional[str] = Field(default=None,max_length=100)
    job_title: Optional[str] = Field(default=None,max_length=100)

class UserLogin(BaseModel):
    """Validate user login credentials."""
    email: EmailStr
    password: str = Field(min_length=1)

class UserResponse(BaseModel):
    """Return user account information without exposing sensitive credentials."""
    model_config=ConfigDict(from_attributes=True)
    id: int
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    role: UserRole
    is_active: bool 
    created_at: datetime
    business_unit: Optional[str] = Field(default=None,max_length=100)
    group: Optional[str] = Field(default=None,max_length=100)
    job_title: Optional[str] = Field(default=None,max_length=100)
    last_login: Optional[datetime] = Field(default=None)

class Token(BaseModel):
    """Returns a response after a successful authentication"""
    access_token: str
    token_type: str = Field(default="bearer")

# ====== Finding Schemas ======
class FindingCreate(BaseModel):
    """Validates submitted information for when an employee creates a new audit finding"""
    client: Optional[str] = Field(default=None, max_length=255)
    remediation_deadline: datetime
    topic: str = Field(min_length =1, max_length=255)
    pm_assigned_id: Optional[int] = Field(default=None, gt=0)
    assigned_to_id: Optional[int] = Field(default=None, gt=0)
    group: Optional[str] = Field(default=None, max_length=100)
    business_unit: Optional[str] = Field(default=None, max_length=100)
    risk_level: RiskLevel
    details: Optional[str] = Field(default=None)
    response_by_id: int = Field(gt=0)

class FindingUpdate(BaseModel):
    """Schema to help support partial updates for PATCH endpoint"""
    client: Optional[str] = Field(default=None, max_length=255)
    remediation_deadline: Optional[datetime] = Field(default=None)
    topic: Optional[str] = Field(default=None, min_length =1, max_length=255)
    group: Optional[str] = Field(default=None, max_length=100)
    business_unit: Optional[str] = Field(default=None, max_length=100)
    risk_level: Optional[RiskLevel] = Field(default=None)
    details: Optional[str] = Field(default=None)

class FindingResponse(BaseModel):
    """Return audit finding information to the API client."""
    model_config=ConfigDict(from_attributes=True)
    id: int
    date_entered: datetime
    client: Optional[str] = Field(default=None, max_length=255)
    remediation_deadline: datetime
    topic: str = Field(min_length =1, max_length=255)
    pm_assigned_id: Optional[int] = Field(default=None, gt=0)
    assigned_to_id: Optional[int] = Field(default=None, gt=0)
    status: FindingStatus
    group: Optional[str] = Field(default=None, max_length=100)
    business_unit: Optional[str] = Field(default=None, max_length=100)
    risk_level: RiskLevel
    details: Optional[str] = Field(default=None)
    response_by_id: int = Field(gt=0)
    date_closed: Optional[datetime] = Field(default=None)
    is_archived: bool

class FindingAssignment(BaseModel):
    """Validates requests to assign or reassign audit findings"""
    pm_assigned_id: Optional[int] = Field(default=None,gt=0)
    assigned_to_id: Optional[int] = Field(default=None,gt=0)
    response_by_id: Optional[int] = Field(default=None,gt=0)

class FindingStatusUpdate(BaseModel):
    """Validates requests to change the status of an existing audit finding"""
    status: FindingStatus

# ====== Task Schemas ======

class TaskCreate(BaseModel):
    """Validates the creation of tasks"""
    title: str = Field(min_length=1,max_length=255)
    description: Optional[str] = Field(default = None)
    questionnaire_id: Optional[int] = Field(default = None, gt=0)
    finding_id: Optional[int] = Field(default=None,gt=0)
    priority: TaskPriority
    due_date: datetime 

class TaskUpdate(BaseModel):
    """Validates partial updates to tasks"""
    title: Optional[str] =Field(default=None,min_length=1,max_length=255)
    description: Optional[str] = Field(default=None)
    questionnaire_id: Optional[int] = Field(default=None,gt=0)
    finding_id: Optional[int] = Field(default=None,gt=0)
    due_date: Optional[datetime] = Field(default = None)

class TaskResponse(BaseModel):
    """Response schema for tasks"""
    id: int
    title: str
    status: TaskStatus
    description: Optional[str] = Field(default=None)
    questionnaire_id: Optional[int] = Field(default=None)
    finding_id: Optional[int] = Field(default=None)
    assigned_to_id: int
    priority: TaskPriority
    due_date: datetime
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class TaskPriorityUpdate(BaseModel):
    """Update Priority on task"""
    priority: TaskPriority

class TaskStatusUpdate(BaseModel):
    """Update Status on task"""
    status: TaskStatus

class DocumentCreate(BaseModel):
    """Validate document metadata during upload"""
    title: str = Field(min_length=1,max_length=255)
    version: str = Field(min_length=1,max_length=50)
    date_published: datetime
class DocumentUpdate(BaseModel):
    """Update existing document metadata"""
    title: Optional[str] = Field(default=None,min_length=1,max_length=255)
    version: Optional[str] = Field(default=None,min_length=1,max_length=50)
    date_published: Optional[datetime] = Field(default=None)
class DocumentResponse(BaseModel):
    """Return document information"""
    id: int
    title: str
    file_name: str
    version: str
    file_type: DocumentFileType
    date_published: datetime
    date_uploaded: datetime
    uploaded_by_id: int
    is_archived: bool
    indexing_status:IndexingStatus

    model_config=ConfigDict(from_attributes=True)

class DocumentReplace(BaseModel):
    """Validate metadata for a replacement file"""
    version: str = Field(min_length=1, max_length=50)
    date_published: datetime

# ====== Questionnaire Schemas ======

class QuestionnaireCreate(BaseModel):
    """Validate the creation of a Questionnaire"""
    client: str = Field(min_length=1,max_length=255)
    line_of_business: str = Field(min_length=1, max_length=100)
    application_in_scope: str = Field(min_length=1,max_length=255)
    deadline: datetime
    questions: Optional[str] = Field(default=None)
    analyst_assigned_id: int = Field(gt =0)

class QuestionnaireUpdate(BaseModel):
    """Validates the partial update of a Questionnaire"""
    client: Optional[str] = Field(default=None,min_length=1,max_length=255)
    line_of_business: Optional[str] = Field(default=None,min_length=1,max_length=100)
    application_in_scope: Optional[str] = Field(default=None,min_length=1,max_length=255)
    deadline: Optional[datetime] = Field(default=None)
    questions: Optional[str] = Field(default=None)

class QuestionnaireResponse(BaseModel):
    """Validates the response back to the API client for questionnaires"""
    id: int
    client: str
    line_of_business: str
    application_in_scope: str
    deadline: datetime
    questions: Optional[str] = Field(default=None)
    analyst_assigned_id: int
    status: QuestionnaireStatus
    date_entered: datetime
    date_completed: Optional[datetime] = Field(default=None)

    model_config=ConfigDict(from_attributes=True)

class QuestionnaireStatusUpdate(BaseModel):
    """Validates the ability to update status"""
    status: QuestionnaireStatus

class QuestionnaireAssignmentUpdate(BaseModel):
    """Validates the ability to update assignment"""
    analyst_assigned_id: int = Field(gt=0)

class QuestionnaireAttachmentResponse(BaseModel):
    """Questionnaire response will return attachment metadata without showing the internal file path"""
    id: int
    questionnaire_id: int
    file_name: str
    file_type: DocumentFileType
    uploaded_by_id: int
    uploaded_at: datetime

    model_config = ConfigDict(from_attributes=True)

# ====== Dashboard Schemas ======

class DashboardPeriod(str, Enum):
    """Defines available dashboard reporting periods."""

    ALL = "all"
    MONTH = "month"
    QUARTER = "quarter"
    YEAR = "year"


class DashboardMetrics(BaseModel):
    """Represents dashboard summary counts."""

    total: int = Field(ge=0)
    open: int = Field(ge=0)
    closed: int = Field(ge=0)


class DashboardTaskResponse(BaseModel):
    """Represents a task displayed on the dashboard."""

    id: int
    title: str
    status: TaskStatus
    priority: TaskPriority
    due_date: datetime

    model_config = ConfigDict(from_attributes=True)


class DashboardResponse(BaseModel):
    """Represents the authenticated user's dashboard."""

    findings_period: DashboardPeriod
    questionnaires_period: DashboardPeriod

    findings: DashboardMetrics
    tasks: DashboardMetrics
    questionnaires: DashboardMetrics

    top_tasks: list[DashboardTaskResponse]

class AIAskRequest(BaseModel):
    """AI Question Request """
    question: str = Field(min_length=1,max_length=2000)

class AISource(BaseModel):
    """Source information Model"""
    document_id: int
    title: str
    version: str
    file_name: str
    date_published: datetime
    chunk_index: int
    distance: float

class AIAskResponse(BaseModel):
    """Response to an employee question"""
    answer: str
    sources: list[AISource]
    disclaimer: str

class AIHealthResponse(BaseModel):
    """Response for AI service health"""
    status: str
    chromadb: str
    ollama: str


class AIStatsResponse(BaseModel):
    """Response for AI indexing statistics"""
    indexed_documents: int
    total_chunks: int
    model: str
