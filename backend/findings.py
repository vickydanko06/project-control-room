"""
Project Control Room - Findings management API

"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Optional
from datetime import datetime, timezone

from backend.database import get_db
from backend.models import Finding, User, UserRole, FindingStatus, RiskLevel
from backend.schemas import FindingCreate, FindingUpdate, FindingResponse, FindingAssignment, FindingStatusUpdate
from backend.auth import get_current_user, require_roles

router = APIRouter(prefix="/findings", tags=["Findings"])

@router.post(
    "",
    response_model=FindingResponse,
    status_code=status.HTTP_201_CREATED
)
def create_finding(
    finding_data: FindingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ANALYST,
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
) -> Finding:
    """Allow authorized employees to create audit findings."""

    # Validate project manager
    if finding_data.pm_assigned_id is not None:
        project_manager = db.query(User).filter(
            User.id == finding_data.pm_assigned_id
        ).first()

        if not project_manager:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project manager not found"
            )

    #Validate Assigned employee
    if finding_data.assigned_to_id is not None:
        assigned_user = db.query(User).filter(User.id == finding_data.assigned_to_id).first()

        if not assigned_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assigned employee not found"
            )

    #Validate Response Owner
    response_user = db.query(User).filter(User.id == finding_data.response_by_id).first()

    if not response_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Response owner not found"
        )

    try:
        new_finding = Finding(
            client=finding_data.client,
            remediation_deadline=finding_data.remediation_deadline,
            topic=finding_data.topic,
            pm_assigned_id=finding_data.pm_assigned_id,
            assigned_to_id=finding_data.assigned_to_id,
            group=finding_data.group,
            business_unit=finding_data.business_unit,
            risk_level=finding_data.risk_level,
            details=finding_data.details,
            response_by_id=finding_data.response_by_id
        )
        db.add(new_finding)
        db.commit()
        db.refresh(new_finding)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code = status.HTTP_409_CONFLICT,
            detail="Unable to create finding due to a database constraint violation"
        )
    return new_finding

@router.get(
    "",
    response_model=list[FindingResponse]
)
def get_findings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    finding_status: Optional[FindingStatus] = None,
    risk_level: Optional[RiskLevel] = None,
    assigned_to_id: Optional[int] = None,
    include_archived: bool = False
) -> list[Finding]:
    """Retrieve findings with optional filters."""

    query = db.query(Finding)

    if not include_archived:
        query=query.filter(Finding.is_archived ==False)
    if finding_status is not None:
        query=query.filter(Finding.status == finding_status)
    if risk_level is not None:
        query=query.filter(Finding.risk_level == risk_level)
    if assigned_to_id is not None:
        query=query.filter(Finding.assigned_to_id ==assigned_to_id)

    query =query.order_by(Finding.date_entered.desc())
    return query.all()

@router.get(
    "/{finding_id}",
    response_model=FindingResponse
)
def get_finding(
    finding_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Finding:
    """Retrieve an individual finding by its ID"""

    finding=db.query(Finding).filter(Finding.id ==finding_id).first()
    if not finding:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Finding not found"
        )
    return finding