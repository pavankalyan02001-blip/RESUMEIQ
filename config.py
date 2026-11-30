import os

SECRET_KEY = os.environ.get("SECRET_KEY", "resumeiq-local-development-key")
MAX_CONTENT_LENGTH = 5 * 1024 * 1024
UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {".pdf", ".docx"}
