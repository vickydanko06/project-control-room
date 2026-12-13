# Use a lightweight Python base image
FROM python:3.12-slim

# Configure Python environment
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set the working directory
WORKDIR /app

# Install frontend dependencies
RUN pip install --no-cache-dir \
    streamlit==1.68.0 \
    requests==2.34.2 \
    pandas==3.0.6 \
    numpy==1.26.4 \
    pyarrow==19.0.1 \
    Jinja2==3.1.6

# Copy frontend application
COPY frontend/ ./frontend/

# Copy Streamlit theme configuration
COPY .streamlit/ ./.streamlit/

# Expose Streamlit port
EXPOSE 8503

# Start the frontend application
CMD ["python", "-m", "streamlit", "run", "frontend/app.py", "--server.address=0.0.0.0", "--server.port=8503"]