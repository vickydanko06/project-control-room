# Use a lightweight Python base image
FROM python:3.12-slim

# Configure Python environment
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set the working directory
WORKDIR /app

# Install Python dependencies
COPY requirements.txt .

RUN pip install --no-cache-dir \
    torch==2.2.2 \
    --index-url https://download.pytorch.org/whl/cpu

RUN pip install --no-cache-dir -r requirements.txt

# Copy backend application and RAG pipeline
COPY backend/ ./backend/
COPY rag/ ./rag/

# Create application data directory
RUN mkdir -p /app/data/

# Expose FastAPI port
EXPOSE 8001

# Start the backend application
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8001"]