"""
Project Control Room - Document Text Extraction

Extracts text from supported repository documents
for chunking, embedding and indexing.
"""

from pathlib import Path
from pypdf import PdfReader
from docx import Document


def extract_txt(file_path: Path) -> str:
    """Extract text from a plain text document."""
    content = file_path.read_text(encoding="utf-8")
    return content

def extract_pdf(file_path: Path) -> str:
    """Extract text from a PDF document."""
    reader = PdfReader(file_path)
    pages = []

    for page in reader.pages:
        page_text = page.extract_text()

        if page_text:
            pages.append(page_text)

    combined_text = "\n\n".join(pages)
    return combined_text

def extract_docx(file_path: Path) -> str:
    """Extract text from a Word document."""

    document = Document(file_path)
    paragraphs = []

    for paragraph in document.paragraphs:
        paragraph_text = paragraph.text

        if paragraph_text:
            paragraphs.append(paragraph_text)

    combined_text = "\n\n".join(paragraphs)
    return combined_text

def extract_text(file_path: Path) -> str:
    """Extract text based on the document's file type."""

    # Determine the file extension
    extension = file_path.suffix.lower()

    # If TXT, call extract_txt
    if extension == ".txt":
        return extract_txt(file_path)

    # If PDF, call extract_pdf
    elif extension == ".pdf":
        return extract_pdf(file_path)
    # If DOCX, call extract_docx
    elif extension == ".docx":
        return extract_docx(file_path)

    # Otherwise, raise a ValueError
    else:
        raise ValueError("Unsupported file type.")
