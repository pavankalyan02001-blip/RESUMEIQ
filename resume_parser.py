import re
from pathlib import Path
from PyPDF2 import PdfReader
from docx import Document

def extract_text(file_path):
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    if suffix == ".docx":
        return "\n".join(p.text for p in Document(str(path)).paragraphs)
    raise ValueError("Only PDF and DOCX files are supported.")

def clean_text(text):
    return re.sub(r"\s+", " ", text).strip().lower()
