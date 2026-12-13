import zipfile
from pathlib import Path

TEXT_EXTENSIONS = {".md", ".markdown", ".txt"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | {".docx", ".pdf"}


class UnsupportedFormatError(ValueError):
    """The file extension is not one of the supported specification formats."""


class EmptyDocumentError(ValueError):
    """No text could be extracted from the document."""


class InvalidDocumentError(ValueError):
    """The file content does not match its extension (corrupt or mislabelled)."""


def _check_signature(path: Path, ext: str) -> None:
    """Reject files whose content does not match their extension."""
    if ext == ".docx" and not zipfile.is_zipfile(path):
        raise InvalidDocumentError(f"{path.name} is not a valid DOCX file")
    if ext == ".pdf":
        with path.open("rb") as handle:
            if b"%PDF-" not in handle.read(1024):
                raise InvalidDocumentError(f"{path.name} is not a valid PDF file")


def to_markdown(path: str | Path) -> str:
    """Convert a specification (Markdown, DOCX or PDF) to Markdown text."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise UnsupportedFormatError(f"Unsupported format '{ext}'. Supported: {allowed}")
    _check_signature(path, ext)

    if ext in TEXT_EXTENSIONS:
        text = path.read_text(encoding="utf-8-sig")
    elif ext == ".docx":
        from markitdown import MarkItDown

        text = MarkItDown().convert(str(path)).text_content
    else:
        import pymupdf4llm

        text = pymupdf4llm.to_markdown(str(path))

    if not text.strip():
        raise EmptyDocumentError(f"No extractable text in {path.name}")
    return text
