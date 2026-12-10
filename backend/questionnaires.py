"""
Project Control Room - Questionnaire Management

Provides questionnaire creation, retrieval, updates,
status management, analyst assignment, and secure
attachment management.
"""
from fastapi import (APIRouter,Depends,HTTPException,status,UploadFile,File)
from fastapi.responses import FileResponse

from pathlib import Path
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Optional
from datetime import datetime, timezone

from backend.database import get_db
from backend.models import (
    Questionnaire,
    QuestionnaireAttachment,
    QuestionnaireStatus,
    DocumentFileType,
    User,
    UserRole
)
from backend.schemas import (
    QuestionnaireCreate,
    QuestionnaireUpdate,
    QuestionnaireResponse,
    QuestionnaireStatusUpdate,
    QuestionnaireAssignmentUpdate,
    QuestionnaireAttachmentResponse
)
from backend.auth import get_current_user, require_roles
from backend.documents import validate_file_type,generate_unique_filename,validate_file_size

router = APIRouter(
    prefix="/questionnaires",
    tags=["Questionnaires"]
)

ATTACHMENT_STORAGE = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "questionnaire_attachments"
)

ATTACHMENT_STORAGE.mkdir(
    parents=True,
    exist_ok=True
)

def save_questionnaire_attachment(
    file: UploadFile
) -> tuple[str, str, DocumentFileType]:
    """
    Validate and securely save a questionnaire attachment.

    Return the original filename, stored file path,
    and file type.
    """

    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required"
        )

    original_filename = Path(
        file.filename.replace("\\", "/")
    ).name

    if len(original_filename) > 255:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename exceeds maximum length"
        )

    file_type = validate_file_type(original_filename)
    stored_filename = generate_unique_filename(original_filename)

    file_path = ATTACHMENT_STORAGE / stored_filename

    file_size = 0
    file_created = False

    try:
        with file_path.open("xb") as destination:
            file_created = True

            while chunk := file.file.read(1024 * 1024):
                file_size += len(chunk)
                validate_file_size(file_size)
                destination.write(chunk)

        validate_file_size(file_size)

    except HTTPException:
        if file_created:
            file_path.unlink(missing_ok=True)
        raise

    except OSError:
        if file_created:
            file_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save questionnaire attachment"
        )

    return original_filename, str(file_path), file_type

@router.post(
    "",
    response_model=QuestionnaireResponse,
    status_code=status.HTTP_201_CREATED
)
def create_questionnaire(
    questionnaire_data: QuestionnaireCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ANALYST,
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
) -> Questionnaire:
    """Allow authorized employees to create questionnaires."""

    assigned_analyst = db.query(User).filter(User.id == questionnaire_data.analyst_assigned_id).first()

    if assigned_analyst is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assigned analyst not found"
        )

    if not assigned_analyst.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned analyst is inactive"
        )

    if assigned_analyst.role not in(UserRole.ANALYST,
        UserRole.MANAGER,
        UserRole.ADMIN
    ):
        raise HTTPException(
            status_code =status.HTTP_400_BAD_REQUEST,
            detail = "Assigned user must have an eligible role"
        )

    try:
        new_questionnaire = Questionnaire(
            client=questionnaire_data.client,
            line_of_business=questionnaire_data.line_of_business,
            application_in_scope=questionnaire_data.application_in_scope,
            deadline=questionnaire_data.deadline,
            questions=questionnaire_data.questions,
            analyst_assigned_id=questionnaire_data.analyst_assigned_id
        )
        db.add(new_questionnaire)
        db.commit()
        db.refresh(new_questionnaire)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code = status.HTTP_409_CONFLICT,
            detail="Unable to create questionnaire due to a database constraint violation")
    
    return new_questionnaire

@router.get(
    "",
    response_model=list[QuestionnaireResponse]
)
def get_questionnaires(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    questionnaire_status: Optional[QuestionnaireStatus] = None,
    analyst_assigned_id: Optional[int] = None,
    client: Optional[str] = None,
    line_of_business: Optional[str] = None
) -> list[Questionnaire]:
    """Retrieve questionnaires with optional filters."""

    query = db.query(Questionnaire)

    if questionnaire_status is not None:
        query = query.filter(
            Questionnaire.status == questionnaire_status
        )

    if analyst_assigned_id is not None:
        query = query.filter(
            Questionnaire.analyst_assigned_id == analyst_assigned_id
        )

    if client is not None:
        query = query.filter(Questionnaire.client == client)

    if line_of_business is not None:
        query = query.filter(
            Questionnaire.line_of_business == line_of_business
        )

    query = query.order_by(Questionnaire.date_entered.desc())

    return query.all()

@router.get(
    "/{questionnaire_id}",
    response_model=QuestionnaireResponse
)
def get_questionnaire(
    questionnaire_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Questionnaire:
    """Retrieve an individual questionnaire by its ID."""

    questionnaire = db.query(Questionnaire).filter(
        Questionnaire.id == questionnaire_id
    ).first()

    if not questionnaire:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Questionnaire not found"
        )

    return questionnaire

@router.patch(
    "/{questionnaire_id}",
    response_model=QuestionnaireResponse
)
def update_questionnaire(
    questionnaire_id: int,
    questionnaire_data: QuestionnaireUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ANALYST,
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
) -> Questionnaire:
    """Allow authorized employees to update questionnaires."""

    questionnaire = db.query(Questionnaire).filter(
        Questionnaire.id == questionnaire_id
    ).first()

    if not questionnaire:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Questionnaire not found"
        )

    update_data = questionnaire_data.model_dump(
        exclude_unset=True
    )

    required_fields = [
        "client",
        "line_of_business",
        "application_in_scope",
        "deadline"
    ]

    for field in required_fields:
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"{field} cannot be null"
            )

    try:
        for field, value in update_data.items():
            setattr(questionnaire, field, value)

        db.commit()
        db.refresh(questionnaire)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to update questionnaire due to a database constraint violation"
        )

    return questionnaire

@router.patch(
    "/{questionnaire_id}/status",
    response_model=QuestionnaireResponse
)
def update_questionnaire_status(
    questionnaire_id: int,
    questionnaire_data: QuestionnaireStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ANALYST,
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
) -> Questionnaire:
    """Update questionnaire status and completion date."""

    questionnaire = db.query(Questionnaire).filter(
        Questionnaire.id == questionnaire_id
    ).first()

    if not questionnaire:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Questionnaire not found"
        )

    try:
        questionnaire.status = questionnaire_data.status

        if questionnaire.status == QuestionnaireStatus.COMPLETED:
            if questionnaire.date_completed is None:
                questionnaire.date_completed = datetime.now(timezone.utc)
        else:
            questionnaire.date_completed = None

        db.commit()
        db.refresh(questionnaire)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to update questionnaire status"
        )

    return questionnaire

@router.patch(
    "/{questionnaire_id}/assign",
    response_model=QuestionnaireResponse
)
def assign_questionnaire(
    questionnaire_id: int,
    questionnaire_data: QuestionnaireAssignmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
) -> Questionnaire:
    """Allow managers and admins to reassign questionnaires."""

    questionnaire = db.query(Questionnaire).filter(
        Questionnaire.id == questionnaire_id
    ).first()

    if not questionnaire:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Questionnaire not found"
        )

    assigned_analyst = db.query(User).filter(
        User.id == questionnaire_data.analyst_assigned_id
    ).first()

    if assigned_analyst is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assigned analyst not found"
        )

    if not assigned_analyst.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned analyst is inactive"
        )

    if assigned_analyst.role not in (
        UserRole.ANALYST,
        UserRole.MANAGER,
        UserRole.ADMIN
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned user must have an eligible role"
        )

    try:
        questionnaire.analyst_assigned_id = (
            questionnaire_data.analyst_assigned_id
        )

        db.commit()
        db.refresh(questionnaire)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to reassign questionnaire"
        )

    return questionnaire

@router.post(
    "/{questionnaire_id}/attachments",
    response_model=QuestionnaireAttachmentResponse,
    status_code=status.HTTP_201_CREATED
)
def upload_questionnaire_attachment(
    questionnaire_id: int,
    file: UploadFile = File(),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.ANALYST,
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
) -> QuestionnaireAttachment:
    """Upload an attachment to an existing questionnaire."""

    questionnaire = db.query(Questionnaire).filter(
        Questionnaire.id == questionnaire_id
    ).first()

    if questionnaire is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Questionnaire not found"
        )

    file_name, file_path, file_type = (
        save_questionnaire_attachment(file)
    )

    attachment = QuestionnaireAttachment(
        questionnaire_id=questionnaire_id,
        file_name=file_name,
        file_path=file_path,
        file_type=file_type,
        uploaded_by_id=current_user.id
    )

    try:
        db.add(attachment)
        db.commit()

    except IntegrityError:
        db.rollback()
        Path(file_path).unlink(missing_ok=True)

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to create questionnaire attachment"
        )

    db.refresh(attachment)

    return attachment

@router.get(
    "/{questionnaire_id}/attachments",
    response_model=list[QuestionnaireAttachmentResponse]
)
def get_questionnaire_attachments(
    questionnaire_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> list[QuestionnaireAttachment]:
    """Retrieve all attachments for a questionnaire."""

    questionnaire = db.query(Questionnaire).filter(
        Questionnaire.id == questionnaire_id
    ).first()

    if questionnaire is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Questionnaire not found"
        )

    attachments = db.query(QuestionnaireAttachment).filter(
        QuestionnaireAttachment.questionnaire_id == questionnaire_id
    ).order_by(
        QuestionnaireAttachment.uploaded_at.desc()
    ).all()

    return attachments

@router.get(
    "/{questionnaire_id}/attachments/{attachment_id}/download",
    status_code=status.HTTP_200_OK
)
def download_questionnaire_attachment(
    questionnaire_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Download an attachment belonging to a questionnaire."""

    attachment = db.query(QuestionnaireAttachment).filter(
        QuestionnaireAttachment.id == attachment_id,
        QuestionnaireAttachment.questionnaire_id == questionnaire_id
    ).first()

    if attachment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Questionnaire attachment not found"
        )

    file_path = Path(attachment.file_path).resolve()

    if not file_path.is_relative_to(ATTACHMENT_STORAGE.resolve()):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid attachment storage path"
        )

    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment file not found"
        )

    return FileResponse(
        path=file_path,
        filename=attachment.file_name,
        media_type="application/octet-stream"
    )

@router.delete(
    "/{questionnaire_id}/attachments/{attachment_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_questionnaire_attachment(
    questionnaire_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.MANAGER,
            UserRole.ADMIN
        )
    )
):
    """Permanently delete a questionnaire attachment."""

    attachment = db.query(QuestionnaireAttachment).filter(
        QuestionnaireAttachment.id == attachment_id,
        QuestionnaireAttachment.questionnaire_id == questionnaire_id
    ).first()

    if attachment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Questionnaire attachment not found"
        )

    file_path = Path(attachment.file_path).resolve()

    if not file_path.is_relative_to(ATTACHMENT_STORAGE.resolve()):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid attachment storage path"
        )

    try:
        db.delete(attachment)
        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to delete questionnaire attachment"
        )

    try:
        file_path.unlink(missing_ok=True)

    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Attachment record deleted, but physical file removal failed"
        ) from exc