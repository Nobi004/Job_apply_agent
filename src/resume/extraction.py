"""Text extraction from uploaded resume files with type validation."""

import io
import zipfile

ALLOWED_MIME = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
}
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_BYTES = 10 * 1024 * 1024


class UnsupportedType(Exception):
    """File type is not an allowed resume format."""


class EmptyDocument(Exception):
    """File contains no extractable text."""


def _check_magic(filename: str, raw: bytes, mime: str) -> None:
    """Validate type by magic bytes, not just extension or claimed MIME."""
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS or mime not in ALLOWED_MIME:
        raise UnsupportedType(f"unsupported file type: {filename} ({mime})")
    if mime == "application/pdf" and not raw.startswith(b"%PDF"):
        raise UnsupportedType("not a real PDF file")
    if mime.endswith("wordprocessingml.document") and not raw.startswith(b"PK\x03\x04"):
        raise UnsupportedType("not a real DOCX file")


def extract_text(filename: str, raw: bytes, mime: str = "") -> str:
    """Extract plain text from a resume file. Raises on bad/empty input."""
    if not raw:
        raise EmptyDocument("empty file")
    if len(raw) > MAX_BYTES:
        raise UnsupportedType("file exceeds 10 MB limit")
    if not mime:
        ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        mime = {
            ".pdf": "application/pdf",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".txt": "text/plain",
        }.get(ext, "application/octet-stream")
    _check_magic(filename, raw, mime)
    if mime == "text/plain":
        try:
            text = raw.decode('utf-8', errors='strict')
        except UnicodeError:
            raise UnsupportedType('Text resumes must use UTF-8 encoding') from None
    elif mime == "application/pdf":
        from pypdf import PdfReader

        try:
            reader = PdfReader(io.BytesIO(raw))
            if len(reader.pages) > 100:
                raise UnsupportedType('Resume exceeds 100 pages')
            text = '\n'.join((page.extract_text() or '') for page in reader.pages)
        except UnsupportedType:
            raise
        except Exception:
            raise UnsupportedType('PDF could not be read; upload an unencrypted text-based PDF') from None
    else:
        from docx import Document

        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > 20 * 1024 * 1024:
                    raise UnsupportedType('DOCX expanded size exceeds 20 MB')
            doc = Document(io.BytesIO(raw))
            text = '\n'.join(p.text for p in doc.paragraphs)
        except UnsupportedType:
            raise
        except Exception:
            raise UnsupportedType('DOCX could not be read') from None
    if not text.strip():
        raise EmptyDocument("no extractable text found")
    return text
