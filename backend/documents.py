"""
Project Control Room - Document Management

Provides document repository functionality, including file validation,
secure file storage, document creation, retrieval, filtering, and downloads.

All document endpoints require authentication. Document creation is
restricted to managers and administrators.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Optional
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from pydantic import ValidationError

from rag.indexing import index_document
from rag.vector_store import remove_document_chunks

from backend.database import get_db
from backend.models import Document, User, UserRole, DocumentFileType, IndexingStatus
from backend.schemas import DocumentCreate, DocumentUpdate, DocumentResponse, DocumentReplace
from backend.auth import get_current_user, require_roles


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["Documents"])


DOCUMENT_STORAGE = (
    Path(__file__).resolve().parent.parent / "data" / "documents"
)

DOCUMENT_STORAGE.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 25 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    ".pdf": DocumentFileType("pdf"),
    ".txt": DocumentFileType("txt"),
    ".doc": DocumentFileType("doc"),
    ".docx": DocumentFileType("docx"),
    ".xls": DocumentFileType("xls"),
    ".xlsx": DocumentFileType("xlsx"),
    ".ppt": DocumentFileType("ppt"),
    ".pptx": DocumentFileType("pptx"),
    ".png": DocumentFileType("png"),
    ".jpg": DocumentFileType("jpg"),
    ".jpeg": DocumentFileType("jpg"),
}


def validate_file_type(filename: str) -> DocumentFileType:
    """
    Validate the uploaded file extension against supported document types.

    Return the corresponding DocumentFileType enum.
    Raise HTTP 415 if the file extension is unsupported.
    """
    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file type"
        )

    return ALLOWED_EXTENSIONS[extension]


def generate_unique_filename(filename: str) -> str:
    """
    Generate a unique storage filename using a UUID.

    Preserve the original file extension while preventing filename
    collisions and avoiding user-controlled storage filenames.
    """
    extension = Path(filename).suffix.lower()
    unique_id = uuid4().hex

    return f"{unique_id}{extension}"


def validate_file_size(file_size: int) -> None:
    """
    Validate that a document is not empty and does not exceed 25 MiB.

    Raise HTTP 400 for an empty file or HTTP 413 if the file
    exceeds the maximum permitted upload size.
    """
    if file_size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is empty"
        )

    if file_size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="File exceeds the maximum allowed size"
        )


def save_uploaded_file(
    file: UploadFile
) -> tuple[str, str, DocumentFileType]:
    """
    Validate and save an uploaded repository document.

    Generate a unique storage filename and write the file in chunks
    while enforcing the maximum upload size. Remove incomplete files
    when a validation or filesystem error occurs.

    Return the original filename, stored file path, and document type.
    """
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required"
        )

    original_filename = Path(
        file.filename.replace("\\", "/")
    ).name

    file_type = validate_file_type(original_filename)
    stored_filename = generate_unique_filename(original_filename)
    file_path = DOCUMENT_STORAGE / stored_filename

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
            detail="Unable to save uploaded file"
        )

    return original_filename, str(file_path), file_type


@router.post(
    "",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED
)
def create_document(
    title: str = Form(),
    version: str = Form(),
    date_published: datetime = Form(),
    file: UploadFile = File(),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.MANAGER, UserRole.ADMIN)
    )
):
    """
    Upload a new document and create its repository database record.

    Validate document metadata, save the uploaded file, and associate
    the document with the authenticated employee.

    Restrict access to managers and administrators. Roll back the
    database transaction and remove the uploaded file if a database
    constraint violation occurs.
    """
    try:
        document_data = DocumentCreate(
            title=title,
            version=version,
            date_published=date_published
        )

    except ValidationError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid document metadata"
        )

    file_name, file_path, file_type = save_uploaded_file(file)

    document = Document(
        title=document_data.title,
        version=document_data.version,
        date_published=document_data.date_published,
        file_name=file_name,
        file_path=file_path,
        file_type=file_type,
        uploaded_by_id=current_user.id
    )

    try:
        db.add(document)
        db.commit()

    except IntegrityError:
        db.rollback()
        Path(file_path).unlink(missing_ok=True)

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to create document due to a database constraint violation"
        )

    db.refresh(document)

    index_document(db, document, DOCUMENT_STORAGE)

    db.refresh(document)

    return document


@router.get(
    "",
    response_model=list[DocumentResponse],
    status_code=status.HTTP_200_OK
)
def get_documents(
    file_type: Optional[DocumentFileType] = None,
    indexing_status: Optional[IndexingStatus] = None,
    include_archived: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve and filter repository documents.

    Support optional filtering by file type, indexing status, and
    archived status. Exclude archived documents by default.

    Return matching documents in ascending title order.
    Available to all authenticated employees.
    """
    query = db.query(Document)

    if not include_archived:
        query = query.filter(Document.is_archived.is_(False))

    if file_type is not None:
        query = query.filter(Document.file_type == file_type)

    if indexing_status is not None:
        query = query.filter(
            Document.indexing_status == indexing_status
        )

    return query.order_by(Document.title.asc()).all()


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
    status_code=status.HTTP_200_OK
)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve an individual repository document by its unique ID.

    Return document metadata without exposing the internal storage path.
    Raise HTTP 404 if the requested document does not exist.

    Available to all authenticated employees.
    """
    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    return document


@router.get(
    "/{document_id}/download",
    status_code=status.HTTP_200_OK
)
def download_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Download the physical file associated with a repository document.

    Validate that the stored file path is within the authorized
    document storage directory and that the physical file exists.

    Return the file using its original filename. Raise HTTP 403 for
    an invalid storage path or HTTP 404 if the document or file
    cannot be found.

    Available to all authenticated employees.
    """
    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    file_path = Path(document.file_path).resolve()

    if not file_path.is_relative_to(DOCUMENT_STORAGE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid document storage path"
        )

    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document file not found"
        )

    return FileResponse(
        path=file_path,
        filename=document.file_name,
        media_type="application/octet-stream"
    )

@router.patch(
    "/{document_id}/metadata",
    response_model=DocumentResponse,
    status_code=status.HTTP_200_OK
)
def update_document_metadata(
    document_id: int,
    document_data: DocumentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.MANAGER, UserRole.ADMIN)
    )
):
    """
    Update metadata for an existing repository document.

    Allow partial updates to the title, version, and publication date
    without modifying the physical file.

    Reindex active documents to synchronize citation metadata.
    Preserve the archived status of archived documents.

    Raise HTTP 404 if the document does not exist, HTTP 422 for
    invalid metadata values, or HTTP 409 if a database constraint
    violation occurs.

    Restrict access to managers and administrators.
    """

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    update_data = document_data.model_dump(exclude_unset=True)

    for field in ["title", "version", "date_published"]:
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{field} cannot be null"
            )

    try:
        for field, value in update_data.items():
            setattr(document, field, value)

        # Mark active documents for reindexing
        if not document.is_archived:
            document.indexing_status = IndexingStatus.PENDING

        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to update document metadata"
        )

    db.refresh(document)

    # Synchronize document metadata with ChromaDB
    if not document.is_archived:
        index_document(db, document, DOCUMENT_STORAGE)
        db.refresh(document)

    return document

@router.patch(
    "/{document_id}/replace",
    response_model=DocumentResponse,
    status_code=status.HTTP_200_OK
)
def replace_document(
    document_id: int,
    version: str = Form(),
    date_published: datetime = Form(),
    file: UploadFile = File(),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.MANAGER, UserRole.ADMIN)
    )
):
    """
    Replace an existing repository document with a new file.

    Preserve the document ID and title while updating the file,
    version, publication date, and indexing status.

    Remove the previous file after a successful database commit.

    Restrict access to managers and administrators.
    """
    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    if document.is_archived:
        raise HTTPException(
            status_code=409,
            detail="Archived documents cannot be replaced."
        )
    

    try:
        replacement_data = DocumentReplace(
            version=version,
            date_published=date_published
        )

    except ValidationError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid document metadata"
        )

    old_file_path = Path(document.file_path).resolve()

    if not old_file_path.is_relative_to(DOCUMENT_STORAGE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid document storage path"
        )

    file_name, file_path, file_type = save_uploaded_file(file)

    try:
        document.file_name = file_name
        document.file_path = file_path
        document.file_type = file_type
        document.version = replacement_data.version
        document.date_published = replacement_data.date_published
        document.indexing_status = IndexingStatus.PENDING

        db.commit()

    except IntegrityError:
        db.rollback()
        Path(file_path).unlink(missing_ok=True)

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to replace document"
        )

    old_file_path.unlink(missing_ok=True)

    db.refresh(document)

    index_document(db, document, DOCUMENT_STORAGE)

    db.refresh(document)

    return document

@router.patch(
    "/{document_id}/archive",
    response_model=DocumentResponse,
    status_code=status.HTTP_200_OK
)
@router.patch(
    "/{document_id}/archive",
    response_model=DocumentResponse,
    status_code=status.HTTP_200_OK
)
def archive_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.MANAGER, UserRole.ADMIN)
    )
):
    """
    Archive an existing repository document.

    Preserve the database record and physical file while marking
    the document as archived and removing its indexed chunks.

    Restrict access to managers and administrators.
    """

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    try:
        document.is_archived = True
        document.indexing_status = IndexingStatus.ARCHIVED

        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to archive document"
        )

    db.refresh(document)

    # Remove archived document chunks from ChromaDB
    try:
        remove_document_chunks(document.id)
    except Exception:
        logger.exception(
            "Unable to remove archived document chunks."
        )

    return document

@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.MANAGER, UserRole.ADMIN)
    )
):
    """
    Permanently delete a repository document, its physical file,
    and its indexed chunks.

    Validate the storage path before deleting the database record.
    Remove indexed chunks and the physical file after a successful
    database commit.

    Restrict access to managers and administrators.
    """

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    file_path = Path(document.file_path).resolve()

    if not file_path.is_relative_to(DOCUMENT_STORAGE):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid document storage path"
        )

    try:
        db.delete(document)
        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to delete document"
        )

    # Remove indexed chunks from ChromaDB
    try:
        remove_document_chunks(document_id)
    except Exception:
        logger.exception(
            "Unable to remove deleted document chunks."
        )

    # Remove the physical file
    try:
        file_path.unlink(missing_ok=True)

    except OSError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete physical document file"
        )

    return None