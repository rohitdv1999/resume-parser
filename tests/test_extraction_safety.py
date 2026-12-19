"""Every way a file can be wrong has its own error, and none of them returns an empty resume."""

from __future__ import annotations

import io
import zipfile

import pytest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas

from conftest import make_pdf, make_text_pdf
from resume_parser import (
    EmptyFile,
    EncryptedFile,
    FileTooLarge,
    Limits,
    MalformedFile,
    ParseTimeout,
    ScannedDocument,
    TooComplex,
    TooManyPages,
    UnsupportedFormat,
    parse_bytes,
)


def test_scanned_pdf_is_reported_not_returned_empty() -> None:
    from reportlab.lib.utils import ImageReader

    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=letter)
    # A page that is only a raster image has no text layer at all.
    from PIL import Image

    image = Image.new("L", (200, 100), 255)
    canvas.drawImage(ImageReader(image), 72, 500, 200, 100)
    canvas.showPage()
    canvas.save()
    with pytest.raises(ScannedDocument) as info:
        parse_bytes(buffer.getvalue(), "scan.pdf")
    assert info.value.pages == 1
    assert info.value.code == "scanned_document"


def test_ocr_engine_is_used_when_there_is_no_text_layer() -> None:
    from resume_parser.model import Word

    class Fake:
        def read_pages(self, pdf: bytes, pages: list[int]) -> dict[int, list[Word]]:
            words = []
            for i, text in enumerate(("Dana", "Whitfield")):
                words.append(Word(text, 72 + i * 40, 110 + i * 40, 72, 84, 12.0, False))
            return {1: words}

    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=letter)
    canvas.showPage()
    canvas.save()
    resume = parse_bytes(buffer.getvalue(), "scan.pdf", ocr=Fake())  # type: ignore[arg-type]
    assert resume.source.ocr_used
    assert resume.contact.name is not None and resume.contact.name.value == "Dana Whitfield"


def test_garbage_pdf_is_malformed() -> None:
    with pytest.raises(MalformedFile):
        parse_bytes(b"%PDF-1.7\nthis is not a pdf\n", "x.pdf")


def test_garbage_docx_is_malformed() -> None:
    with pytest.raises(MalformedFile):
        parse_bytes(b"PK\x03\x04 not really a zip", "x.docx")


def test_zip_that_is_not_a_docx_is_unsupported() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("hello.txt", "hi")
    with pytest.raises(UnsupportedFormat):
        parse_bytes(buffer.getvalue(), "x.docx")


def test_zip_bomb_is_refused_before_it_is_expanded() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", b"a" * 5_000_000)
    with pytest.raises(TooComplex):
        parse_bytes(buffer.getvalue(), "x.docx", limits=Limits(max_docx_expanded_bytes=1_000_000))


def test_encrypted_pdf() -> None:
    buffer = io.BytesIO()
    from reportlab.lib import pdfencrypt

    canvas = Canvas(buffer, pagesize=letter, encrypt=pdfencrypt.StandardEncryption("secret", canPrint=0))
    canvas.drawString(72, 700, "Dana Whitfield")
    canvas.showPage()
    canvas.save()
    with pytest.raises(EncryptedFile):
        parse_bytes(buffer.getvalue(), "x.pdf")


def test_size_limit() -> None:
    with pytest.raises(FileTooLarge):
        parse_bytes(b"a" * 1000, "x.txt", limits=Limits(max_bytes=999))


def test_page_limit() -> None:
    data = make_pdf([[(72, 72, f"Page {i} text")] for i in range(4)])
    with pytest.raises(TooManyPages):
        parse_bytes(data, "x.pdf", limits=Limits(max_pages=3))


def test_time_budget() -> None:
    data = make_text_pdf([f"Line number {i} of the resume" for i in range(40)])
    with pytest.raises(ParseTimeout):
        parse_bytes(data, "x.pdf", limits=Limits(max_seconds=0.0))


def test_empty_and_unknown() -> None:
    with pytest.raises(EmptyFile):
        parse_bytes(b"", "x.pdf")
    with pytest.raises(UnsupportedFormat):
        parse_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64, "x.png")


def test_extension_does_not_decide_the_format() -> None:
    data = make_text_pdf(["Dana Whitfield", "dana@example.com"])
    assert parse_bytes(data, "resume.txt").source.kind == "pdf"
