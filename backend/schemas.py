"""
Project Control Room - API Schemas

API Schemas 
"""

from pydantic import BaseModel, EmailStr, Field, ConfigDict
from datetime import datetime
from typing import Optional

from backend.models import UserRole, FindingStatus, RiskLevel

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