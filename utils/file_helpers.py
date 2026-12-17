import os
import uuid
import zipfile
from pathlib import Path
from typing import Dict, Iterable, Tuple
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


def ensure_directory(directory_path: str | Path) -> Path:
    """Create the target directory if it does not already exist."""
    path = Path(directory_path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def validate_resume_file_content(
    file_storage: FileStorage,
    allowed_extensions: Iterable[str],
    max_bytes: int,
) -> Tuple[bool, str, str]:
    """
    Validate file extension, file size, and actual file signature/structure.

    Returns (is_valid, file_extension, error_message).
    """
    filename = file_storage.filename or ""
    if not filename or "." not in filename:
        return False, "", "Please select a valid PDF or DOCX file."

    ext = filename.rsplit(".", 1)[1].lower()
    allowed_set = {e.lower() for e in allowed_extensions}
    if ext not in allowed_set:
        return False, ext, "Unsupported file format. Only PDF and DOCX files are allowed."

    stream = file_storage.stream
    stream.seek(0, os.SEEK_END)
    file_size = stream.tell()
    stream.seek(0)

    if file_size <= 0:
        return False, ext, "The uploaded file is empty (0 bytes)."

    if file_size > max_bytes:
        max_mb = round(max_bytes / (1024 * 1024), 1)
        return False, ext, f"File exceeds the maximum allowed size of {max_mb} MB."

    if ext == "pdf":
        header = stream.read(1024)
        stream.seek(0)
        if b"%PDF-" not in header:
            return False, ext, "Invalid PDF file signature. Please upload a genuine PDF document."

    elif ext == "docx":
        try:
            with zipfile.ZipFile(stream, "r") as zf:
                names = set(zf.namelist())
                if "word/document.xml" not in names or "[Content_Types].xml" not in names:
                    stream.seek(0)
                    return False, ext, "Invalid DOCX structure. Please upload a valid Word (.docx) document."
        except zipfile.BadZipFile:
            stream.seek(0)
            return False, ext, "Invalid DOCX file. The file does not match the DOCX archive format."
        stream.seek(0)

    return True, ext, ""


def save_uploaded_resume(
    file_storage: FileStorage,
    upload_folder: str,
    student_id: int,
) -> Dict[str, str | int]:
    """Save a validated resume file to disk using a collision-safe filename."""
    target_dir = ensure_directory(upload_folder)

    original_filename = secure_filename(file_storage.filename or "resume")
    if not original_filename:
        original_filename = "resume"
    ext = original_filename.rsplit(".", 1)[1].lower() if "." in original_filename else ""
    unique_token = uuid.uuid4().hex[:12]
    stored_filename = (
        f"student_{student_id}_{unique_token}.{ext}"
        if ext
        else f"student_{student_id}_{unique_token}"
    )

    destination = target_dir / stored_filename
    file_storage.stream.seek(0)
    file_storage.save(str(destination))
    file_size = os.path.getsize(destination)

    return {
        "original_filename": original_filename,
        "stored_filename": stored_filename,
        "file_path": str(destination),
        "file_type": ext,
        "file_size_bytes": file_size,
    }


def delete_stored_file(file_path: str | Path) -> None:
    """Delete an uploaded resume file from disk if it exists."""
    try:
        path = Path(file_path)
        if path.is_file():
            path.unlink()
    except OSError:
        pass
