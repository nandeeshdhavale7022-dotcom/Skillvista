"""Resume text extraction service for PDF and DOCX documents."""

import re
from pathlib import Path
from typing import Dict, List

import docx
from PyPDF2 import PdfReader


def _clean_extracted_text(raw_text: str) -> str:
    """Normalize line breaks and whitespace while keeping section lines intact."""
    lines: List[str] = []
    for raw_line in (raw_text or "").splitlines():
        normalized = re.sub(r"[ \t]+", " ", raw_line).strip()
        if normalized:
            lines.append(normalized)
    return "\n".join(lines)


class ResumeParserService:
    """Extracts readable text from uploaded PDF and DOCX resumes."""

    @staticmethod
    def get_status() -> Dict[str, str | bool]:
        """Report readiness status of the resume parsing pipeline."""
        return {
            "implemented": True,
            "target_stage": "Stage 5",
            "supported_formats": "PDF, DOCX",
            "message": "PDF (PyPDF2) and DOCX (python-docx) text extraction is active.",
        }

    @staticmethod
    def extract_text(file_path: str | Path, file_type: str) -> str:
        """
        Extract readable text from a PDF or DOCX resume file.

        Raises ValueError when the file is encrypted, corrupted, empty, or scanned
        with no extractable text layer.
        """
        path = Path(file_path)
        if not path.is_file():
            raise ValueError("Uploaded resume file could not be located on the server.")

        fmt = (file_type or "").lower().strip()
        raw_chunks: List[str] = []

        if fmt == "pdf":
            try:
                reader = PdfReader(str(path))
                if reader.is_encrypted:
                    try:
                        decrypt_result = reader.decrypt("")
                        if not decrypt_result:
                            raise ValueError(
                                "This PDF is password-protected and cannot be read."
                            )
                    except Exception as exc:
                        raise ValueError(
                            "This PDF is password-protected and cannot be read."
                        ) from exc

                for page in reader.pages:
                    page_text = page.extract_text() or ""
                    if page_text.strip():
                        raw_chunks.append(page_text)
            except ValueError:
                raise
            except Exception as exc:
                raise ValueError(
                    "Unable to read this PDF file. It may be corrupted or unsupported."
                ) from exc

        elif fmt == "docx":
            try:
                document = docx.Document(str(path))
                for para in document.paragraphs:
                    if para.text.strip():
                        raw_chunks.append(para.text)
                # Many modern resumes place sections in layout tables
                for table in document.tables:
                    for row in table.rows:
                        row_cells = [
                            cell.text.strip() for cell in row.cells if cell.text.strip()
                        ]
                        if row_cells:
                            raw_chunks.append(" | ".join(dict.fromkeys(row_cells)))
            except Exception as exc:
                raise ValueError(
                    "Unable to read this DOCX file. It may be corrupted or invalid."
                ) from exc
        else:
            raise ValueError(f"Unsupported resume file type: {file_type}")

        cleaned = _clean_extracted_text("\n".join(raw_chunks))
        alpha_chars = sum(1 for ch in cleaned if ch.isalpha())
        if len(cleaned) < 25 or alpha_chars < 15:
            raise ValueError(
                "Text extraction was unsuccessful: no readable text was found. "
                "If this is a scanned or image-based PDF, please upload a text-based PDF or DOCX file."
            )

        return cleaned
