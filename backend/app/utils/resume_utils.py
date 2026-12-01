"""Safe validation, storage, and text extraction for uploaded resumes."""

from io import BytesIO
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile

from docx import Document
from pypdf import PdfReader

from app.core.config import get_settings
from app.utils.file_utils import (
    UserFilePathError,
    create_user_file_path,
    relative_user_file_path,
    resolve_user_file_path,
)

MAX_RESUME_SIZE_BYTES = 5 * 1024 * 1024
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
ALLOWED_RESUME_EXTENSIONS = {".pdf", ".docx"}


class ResumeUploadError(ValueError):
    """Raised when an uploaded resume cannot be safely accepted or read."""


def safe_resume_filename(filename: str) -> str:
    """Return a display filename with unsafe path characters removed."""
    basename = Path(filename.replace("\\", "/")).name
    extension = Path(basename).suffix.lower()
    if extension not in ALLOWED_RESUME_EXTENSIONS:
        raise ResumeUploadError("Only PDF and DOCX resumes are supported.")
    stem = Path(basename).stem
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-")
    if not safe_stem:
        safe_stem = "resume"
    return f"{safe_stem[:200]}{extension}"


def validate_resume_upload(filename: str, content: bytes) -> str:
    """Validate extension, size, and file signature; return a safe display name."""
    safe_filename = safe_resume_filename(filename)
    if len(content) > MAX_RESUME_SIZE_BYTES:
        raise ResumeUploadError("Resume files must be 5 MB or smaller.")

    extension = Path(safe_filename).suffix
    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise ResumeUploadError("The uploaded file is not a valid PDF.")
    else:
        try:
            with ZipFile(BytesIO(content)) as archive:
                entries = {item.filename for item in archive.infolist()}
                uncompressed_size = sum(item.file_size for item in archive.infolist())
                if (
                    "[Content_Types].xml" not in entries
                    or "word/document.xml" not in entries
                    or uncompressed_size > MAX_DOCX_UNCOMPRESSED_BYTES
                ):
                    raise ResumeUploadError("The uploaded file is not a valid DOCX.")
        except BadZipFile as exc:
            raise ResumeUploadError("The uploaded file is not a valid DOCX.") from exc

    return safe_filename


def extract_resume_text(content: bytes, extension: str) -> str:
    """Extract readable text from an already validated PDF or DOCX."""
    try:
        if extension == ".pdf":
            reader = PdfReader(BytesIO(content))
            extracted = "\n".join(
                page.extract_text() or ""
                for page in reader.pages
            )
        elif extension == ".docx":
            document = Document(BytesIO(content))
            paragraphs = [paragraph.text for paragraph in document.paragraphs]
            paragraphs.extend(
                cell.text
                for table in document.tables
                for row in table.rows
                for cell in row.cells
            )
            extracted = "\n".join(paragraphs)
        else:
            raise ResumeUploadError("Only PDF and DOCX resumes are supported.")
    except ResumeUploadError:
        raise
    except Exception as exc:
        raise ResumeUploadError("The uploaded resume could not be read.") from exc

    normalized = "\n".join(
        line.strip() for line in extracted.replace("\x00", "").splitlines()
        if line.strip()
    )
    if not normalized:
        raise ResumeUploadError("No readable text found")
    return normalized


def create_resume_file_path(user_id: int, extension: str) -> Path:
    """Create a random, user-scoped path under the configured resume directory."""
    if extension not in ALLOWED_RESUME_EXTENSIONS:
        raise ResumeUploadError("Only PDF and DOCX resumes are supported.")
    try:
        return create_user_file_path(user_id, get_settings().RESUME_DIR, extension)
    except UserFilePathError as exc:
        raise ResumeUploadError("Resume storage is unavailable.") from exc


def store_resume_file_path(path: Path) -> str:
    """Convert an on-disk path to a root-relative database value."""
    try:
        return relative_user_file_path(path, get_settings().RESUME_DIR)
    except UserFilePathError as exc:
        raise ResumeUploadError("Resume storage is unavailable.") from exc


def resolve_resume_file_path(
    user_id: int,
    stored_path: str,
    *,
    must_exist: bool = True,
) -> Path:
    """Resolve a saved resume only inside the requesting user's folder."""
    try:
        return resolve_user_file_path(
            user_id,
            stored_path,
            get_settings().RESUME_DIR,
            ALLOWED_RESUME_EXTENSIONS,
            must_exist=must_exist,
        )
    except UserFilePathError as exc:
        raise ResumeUploadError("The saved resume file was not found.") from exc
