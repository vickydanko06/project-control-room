from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Optional

from backend.database import get_db
from backend.models import (
    Task,
    User,
    UserRole,
    Finding,
    Questionnaire,
    TaskPriority,
    TaskStatus
)
from backend.schemas import (
    TaskCreate,
    TaskUpdate,
    TaskResponse,
    TaskPriorityUpdate,
    TaskStatusUpdate
)
from backend.auth import get_current_user, require_roles


router = APIRouter(prefix="/tasks", tags=["Tasks"])

@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED
)
def create_task(
    task_data: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ANALYST,
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
) -> Task:
    """Create a new task assigned to the authenticated employee."""

    if task_data.finding_id is not None:
        finding =db.query(Finding).filter(Finding.id ==task_data.finding_id).first()
        if finding is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Finding not found"
            )

    if task_data.questionnaire_id is not None:
        questionnaire=db.query(Questionnaire).filter(Questionnaire.id == task_data.questionnaire_id).first()
        if questionnaire is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Questionnaire not found"
            )

    task = Task(
        title=task_data.title,
        description=task_data.description,
        questionnaire_id=task_data.questionnaire_id,
        finding_id=task_data.finding_id,
        priority=task_data.priority,
        due_date=task_data.due_date,
        assigned_to_id=current_user.id
    )

    try:
        db.add(task)
        db.commit()
        db.refresh(task)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to create task due to a database constraint violation"
        )

    return task   

@router.get("/me", response_model=list[TaskResponse])
def get_my_tasks(
    task_status: Optional[TaskStatus] = None,
    priority: Optional[TaskPriority] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> list[Task]:
    """Retrieve tasks assigned to the authenticated employee."""

    query = db.query(Task).filter(Task.assigned_to_id == current_user.id)

    if task_status is not None:
        query = query.filter(Task.status == task_status)

    if priority is not None:
        query = query.filter(Task.priority == priority)

    query = query.order_by(Task.due_date.asc())

    return query.all()

@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Task:
    """Retrieve an individual task owned by the authenticated employee."""

    task=db.query(Task).filter(Task.id == task_id, Task.assigned_to_id == current_user.id).first()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    return task

@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_data: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ANALYST,
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
) -> Task:
    """Update a task owned by the authenticated employee."""
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.assigned_to_id == current_user.id
    ).first()

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    update_data = task_data.model_dump(exclude_unset=True)

    for field in ["title", "due_date"]:
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{field} cannot be null"
            )

    if "finding_id" in update_data and update_data["finding_id"] is not None:
    # Query Finding and validate existence
        finding = db.query(Finding).filter(Finding.id == update_data["finding_id"]).first()  
        if finding is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Finding not found"
            )

    if "questionnaire_id" in update_data and update_data["questionnaire_id"] is not None:
        questionnaire = db.query(Questionnaire).filter(
            Questionnaire.id == update_data["questionnaire_id"]).first()

        if questionnaire is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Questionnaire not found"
            )
    try:
        for field, value in update_data.items():
            setattr(task, field, value)

        db.commit()
        db.refresh(task)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to update task due to a database constraint violation"
        )

    return task

@router.patch("/{task_id}/priority", response_model=TaskResponse)
def update_task_priority(
    task_id: int,
    task_data: TaskPriorityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ANALYST,
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
) -> Task:
    """Update the priority of a task owned by the authenticated employee."""
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.assigned_to_id == current_user.id
    ).first()

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    
    try:
        task.priority =task_data.priority
        db.commit()
        db.refresh(task)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to update task priority"
        )

    return task

@router.patch("/{task_id}/status", response_model=TaskResponse)
def update_task_status(
    task_id: int,
    task_data: TaskStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ANALYST,
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
) -> Task:
    """Update the status of a task owned by the authenticated employee."""
    task = db.query(Task).filter(
        Task.id == task_id,
        Task.assigned_to_id == current_user.id
    ).first()

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    try:
        task.status = task_data.status
        db.commit()
        db.refresh(task)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to update task status"
        )

    return task

@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ANALYST,
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
) -> None:
    """Permanently delete a task owned by the authenticated employee."""

    task = db.query(Task).filter(
        Task.id == task_id,
        Task.assigned_to_id == current_user.id
    ).first()

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    try:
        db.delete(task)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to delete task"
        )
