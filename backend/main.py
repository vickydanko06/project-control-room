"""
Project Control Room - Main Application

Initializes the FastAPI application and provides
basic application and health check endpoints.
"""

from fastapi import FastAPI

# Initialize the FastAPI application
app = FastAPI(title="Project Control Room",version="0.1.0")

@app.get("/")
def root():
    return {"message": "Welcome to Project Control Room!", "status": "running"}

@app.get("/health")
def health():
    return {"status": "healthy"}