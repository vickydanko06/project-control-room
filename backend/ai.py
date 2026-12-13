"""
Project Control Room - AI API

Provides authenticated AI Chat for Audit Questions
"""
import re

from fastapi import APIRouter, Depends, HTTPException

from backend.models import User
from backend.schemas import AIHealthResponse
from backend.auth import get_current_user

from rag.vector_store import get_collection
from rag.ollama_client import check_ollama_health, generate_answer

from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import Document, IndexingStatus
from backend.schemas import AIStatsResponse, AIAskRequest, AIAskResponse, AISource
from rag.config import OLLAMA_MODEL
from rag.retrieval import retrieve_chunks
from rag.prompt_builder import build_prompt, INSUFFICIENT_CONTEXT_RESPONSE

AI_DISCLAIMER = (
    "AI-generated responses are intended to support, not replace, "
    "professional judgment. Employees must review responses and verify "
    "cited source documents before using information for audit responses, "
    "regulatory submissions or compliance decisions."
)

router = APIRouter(
    prefix="/ai",
    tags=["AI"]
)

@router.get("/health", response_model=AIHealthResponse)
def get_ai_health(current_user: User = Depends(get_current_user)
):
    """Check AI service availability."""

    # Check ChromaDB
    try:
        get_collection().count()
        chromadb_status = "ok"
    except Exception:
        chromadb_status = "unavailable"
    # Check Ollama
    if check_ollama_health():
        ollama_status = "connected"
    else:
        ollama_status = "unavailable"

    # Determine overall status
    if ollama_status == "connected" and chromadb_status == "ok":
        overall_status = "ok"
    else:
        overall_status = "degraded"

    # Return response
    return AIHealthResponse(
        status=overall_status,
        chromadb=chromadb_status,
        ollama=ollama_status
    )

@router.get("/stats", response_model=AIStatsResponse)
def get_ai_stats(db:Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    """Retrieve AI repository statistics."""


    indexed_documents = db.query(Document).filter(Document.is_archived.is_(False), Document.indexing_status == IndexingStatus.INDEXED).count()



    try:
        total_chunks=get_collection().count()
    except Exception:
        raise HTTPException(
            status_code = 503,
            detail="ChromaDB is unavailable"
        )

    # TODO: Return AIStatsResponse
    return AIStatsResponse(
    indexed_documents=indexed_documents,
    total_chunks=total_chunks,
    model=OLLAMA_MODEL
)

@router.post("/ask", response_model=AIAskResponse)
def ask_ai(
    request: AIAskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Answer employee questions using repository documents."""

    # Validate question
    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=422,
            detail="Question cannot be empty."
        )

    # Retrieve relevant document chunks
    try:
        chunks = retrieve_chunks(db, question)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Document retrieval is unavailable."
        ) from exc

    # Handle insufficient context
    if not chunks:
        return AIAskResponse(
            answer=INSUFFICIENT_CONTEXT_RESPONSE,
            sources=[],
            disclaimer=AI_DISCLAIMER
        )

    # Build grounded prompt
    prompt = build_prompt(question, chunks)

    # Generate AI answer
    try:
        answer = generate_answer(prompt)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="AI generation is unavailable."
        ) from exc

    # Extract citation numbers
    citations = re.findall(r"\[Source\s*(\d+)\]", answer)

    # Validate citation references
    valid_citations = bool(citations) and all(
        1 <= int(citation) <= len(chunks)
        for citation in citations
    )

    # Reject answers without valid citations
    if not valid_citations:
        return AIAskResponse(
            answer=INSUFFICIENT_CONTEXT_RESPONSE,
            sources=[],
            disclaimer=AI_DISCLAIMER
        )

    # Construct source metadata in original citation order
    sources = [
        AISource(
            document_id=chunk["document_id"],
            title=chunk["title"],
            version=chunk["version"],
            file_name=chunk["file_name"],
            date_published=chunk["date_published"],
            chunk_index=chunk["chunk_index"],
            distance=chunk["distance"]
        )
        for chunk in chunks
    ]

    # Return structured response
    return AIAskResponse(
        answer=answer,
        sources=sources,
        disclaimer=AI_DISCLAIMER
    )