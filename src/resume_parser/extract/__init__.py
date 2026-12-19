"""Format detection and extraction.

The format is decided from the bytes, not the file name: an upload called
``resume.pdf`` that is really a Word file, or a ``.docx`` that is a renamed PDF,
is read as what it is. The name is only a tie-breaker for plain text.
"""

from __future__ import annotations

import zipfile
from io import BytesIO

from ..errors import EmptyFile, FileTooLarge, MalformedFile, UnsupportedFormat
from ..limits import Deadline, Limits
from ..model import Document, SourceKind
from .docx import extract_docx
from .ocr import OcrEngine
from .pdf import extract_pdf
from .text import extract_text

__all__ = ["OcrEngine", "extract_document", "sniff"]

_TEXT_SUFFIXES = (".txt", ".text", ".md")


_IMAGE_MAGIC = (b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"II*\x00", b"MM\x00*", b"RIFF")


def sniff(data: bytes, filename: str | None = None) -> SourceKind:
    """Decide the format from magic bytes."""
    if data.lstrip()[:5] == b"%PDF-":
        return SourceKind.PDF
    if data[:2] == b"PK":
        try:
            with zipfile.ZipFile(BytesIO(data)) as archive:
                if "word/document.xml" in archive.namelist():
                    return SourceKind.DOCX
        except zipfile.BadZipFile as exc:
            raise MalformedFile("the file starts like a DOCX but its archive is damaged") from exc
        raise UnsupportedFormat("a ZIP archive that is not a DOCX file")
    if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        raise UnsupportedFormat("legacy .doc files are not supported; save as DOCX or PDF")
    if data.startswith(_IMAGE_MAGIC):
        raise UnsupportedFormat("image files are not supported; export the resume as PDF or DOCX")
    if data[:4] == b"{\\rt":
        raise UnsupportedFormat("RTF files are not supported; save as DOCX or PDF")
    if filename and not filename.lower().endswith(_TEXT_SUFFIXES):
        suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
        if suffix in {"pdf", "docx"}:
            raise UnsupportedFormat(f"the file is named .{suffix} but its content is not")
    return SourceKind.TEXT


def extract_document(
    data: bytes,
    filename: str | None,
    limits: Limits,
    deadline: Deadline,
    ocr: OcrEngine | None = None,
) -> Document:
    if not data:
        raise EmptyFile("the file is empty")
    if len(data) > limits.max_bytes:
        raise FileTooLarge(f"{len(data)} bytes (limit {limits.max_bytes})")
    kind = sniff(data, filename)
    if kind is SourceKind.PDF:
        return extract_pdf(data, limits, deadline, ocr)
    if kind is SourceKind.DOCX:
        return extract_docx(data, limits, deadline)
    document = extract_text(data)
    if not document.lines:
        raise EmptyFile("the file has no text")
    return document
