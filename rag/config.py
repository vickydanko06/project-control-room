"""
Project Control Room - RAG Configuration

Loads environment variables and defines configuration
settings for the RAG pipeline.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ChromaDB Configuration
CHROMA_PATH = os.getenv("CHROMA_PATH", "./data/chroma_db")
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "control_room_documents")

# Embedding Configuration
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
EMBEDDING_DEVICE = os.getenv("EMBEDDING_DEVICE", "cpu")

# Chunking Configuration
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "150"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "30"))

# Retrieval Configuration
MAX_RESULTS = int(os.getenv("MAX_RESULTS", "5"))
MAX_DISTANCE = float(os.getenv("MAX_DISTANCE", "0.8"))

# Ollama Configuration
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "120"))