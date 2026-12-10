"""
Project Control Room - Dashboard API

Provides authenticated dashboard metrics, independent
reporting period filters, and employee-specific task summaries.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, case, or_, and_
from sqlalchemy.orm import Session

from backend.database import get_db

from backend.models import (
    User,
    Finding,
    FindingStatus,
    Task,
    TaskStatus,
    TaskPriority,
    Questionnaire,
    QuestionnaireStatus
)

from backend.schemas import (
    DashboardPeriod,
    DashboardMetrics,
    DashboardResponse
)

from backend.auth import get_current_user


router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"]
)

def get_task_metrics(
    db: Session,
    user_id: int
) -> DashboardMetrics:
    """Calculate task metrics for the authenticated employee."""

    # Calculate total tasks
    total = db.query(func.count(Task.id)).filter(
        Task.assigned_to_id == user_id
    ).scalar()

    # Calculate closed tasks
    closed = db.query(func.count(Task.id)).filter(
        Task.assigned_to_id == user_id,
        Task.status == TaskStatus.CLOSED
    ).scalar()

    # Calculate open tasks
    open_count = total - closed

    # Return DashboardMetrics
    return DashboardMetrics(
        total=total,
        open=open_count,
        closed=closed
    )

def get_period_start(
    period: DashboardPeriod
) -> datetime | None:
    """Calculate the start of the selected reporting period."""

    now = datetime.now(timezone.utc)

    if period == DashboardPeriod.ALL:
        return None

    if period == DashboardPeriod.MONTH:
        return now.replace(
            day=1,
            hour=0,
            minute=0,
            second=0,
            microsecond=0
        )

    if period == DashboardPeriod.QUARTER:
        quarter_month = ((now.month - 1) // 3) * 3 + 1

        return now.replace(
            month=quarter_month,
            day=1,
            hour=0,
            minute=0,
            second=0,
            microsecond=0
        )

    if period == DashboardPeriod.YEAR:
        return now.replace(
            month=1,
            day=1,
            hour=0,
            minute=0,
            second=0,
            microsecond=0
        )

    raise ValueError("Invalid dashboard reporting period")

def get_finding_metrics(
    db: Session,
    period: DashboardPeriod
) -> DashboardMetrics:
    """Calculate finding metrics for the selected reporting period."""

    period_start = get_period_start(period)

    query = db.query(Finding).filter(
        Finding.is_archived.is_(False)
    )
    if period_start is not None:
        query = query.filter(
            or_(
                Finding.status != FindingStatus.CLOSED,
                Finding.date_closed >= period_start
            )
        )
    total = query.count()

    closed = query.filter(
        Finding.status == FindingStatus.CLOSED
    ).count()

    open_count = total - closed

    return DashboardMetrics(
            total=total,
            open=open_count,
            closed=closed
        )

def get_questionnaire_metrics(
    db: Session,
    period: DashboardPeriod
) -> DashboardMetrics:
    """Calculate questionnaire metrics for the selected reporting period."""

    period_start = get_period_start(period)

    query = db.query(Questionnaire)

    # Apply reporting period filter
    if period_start is not None:
            query = query.filter(
                or_(
                    Questionnaire.status != QuestionnaireStatus.COMPLETED,
                    Questionnaire.date_completed >= period_start
                )
            )
    # Calculate total
    total=query.count()
    # Calculate Completed
    completed=query.filter(
        Questionnaire.status == QuestionnaireStatus.COMPLETED
    ).count()
    # Calculate open
    open_count = total - completed

    # Return DashboardMetrics
    return DashboardMetrics(
        total=total,
        open=open_count,
        closed=completed
    )

def get_top_tasks(
    db: Session,
    user_id: int
) -> list[Task]:
    """Retrieve the employee's five highest-ranked outstanding tasks."""

    priority_order = case(
        (Task.priority == TaskPriority.CRITICAL, 1),
        (Task.priority == TaskPriority.HIGH, 2),
        (Task.priority == TaskPriority.MEDIUM, 3),
        (Task.priority == TaskPriority.LOW, 4),
        (Task.priority == TaskPriority.VERY_LOW, 5),
        else_=6
    )

    return db.query(Task).filter(
        Task.assigned_to_id == user_id,
        Task.status != TaskStatus.CLOSED
    ).order_by(
        Task.due_date.asc(),
        priority_order.asc(),
        Task.id.asc()
    ).limit(5).all()

@router.get("", response_model=DashboardResponse)
def get_dashboard(
    findings_period: DashboardPeriod = DashboardPeriod.ALL,
    questionnaires_period: DashboardPeriod = DashboardPeriod.ALL,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> DashboardResponse:
    """Retrieve dashboard metrics for the authenticated employee."""

    return DashboardResponse(
        findings_period=findings_period,
        questionnaires_period=questionnaires_period,
        findings=get_finding_metrics(db, findings_period),
        tasks=get_task_metrics(db, current_user.id),
        questionnaires=get_questionnaire_metrics(
            db, questionnaires_period
        ),
        top_tasks=get_top_tasks(db, current_user.id)
    )