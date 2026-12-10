"""
Project Control Room - Main Application

Initializes the FastAPI application, authentication router integration, automatic database initialization, and provides basic application and health check endpoints.
"""

from fastapi import FastAPI

from contextlib import asynccontextmanager

from backend.auth import router as auth_router
from backend.findings import router as findings_router
from backend.tasks import router as tasks_router
from backend.documents import router as documents_router
from backend.questionnaires import router as questionnaires_router
from backend.dashboard import router as dashboard_router
from backend.ai import router as ai_router

from backend.database import init_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and shutdown."""
    init_db()
    yield

# Initialize the FastAPI application
app = FastAPI(title="Project Control Room",version="0.1.0", lifespan=lifespan)

#Connect Authentication Router
app.include_router(auth_router)
app.include_router(findings_router)
app.include_router(tasks_router)
app.include_router(documents_router)
app.include_router(questionnaires_router)
app.include_router(dashboard_router)
app.include_router(ai_router)

@app.get("/")
def root():
    return {"message": "Welcome to Project Control Room!", "status": "running"}

@app.get("/health")
def health():
    return {"status": "healthy"}