"""PDF text layers via pdfplumber.

pdfplumber is used because it exposes what a résumé parser actually needs and a
plain text dump hides: per-word position, font name and size, and link
annotations. Position drives reading order; font drives heading detection.

Three failure modes are handled explicitly instead of returning an empty résumé:

* encrypted files and malformed files raise typed errors;
* a PDF with pages but no text layer is a scan, and raises
  :class:`~resume_parser.errors.ScannedDocument` unless an OCR engine is given;
* a PDF where only *some* pages lack text is read, and the gap is reported.
"""

from __future__ import annotations

import io
import re
from typing import Any

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect

from ..errors import (
    EncryptedFile,
    MalformedFile,
    OcrFailed,
    ScannedDocument,
    TooComplex,
    TooManyPages,
)
from ..layout.reading_order import page_lines
from ..limits import Deadline, Limits
from ..model import Document, Line, LinkAnnotation, PageInfo, SourceKind, Word
from .ocr import OcrEngine

_BOLD = re.compile(r"bold|black|heavy|semibold|demi", re.I)
_SYMBOLIC = re.compile(r"dingbat|symbol|wingding|webding|zapf", re.I)
_SUBSET_PREFIX = re.compile(r"^[A-Z]{6}\+")
#: A text layer with fewer letters than this across the whole file is treated as empty.
_MIN_TEXT_LETTERS = 20


def _to_word(raw: dict[str, Any]) -> Word:
    font = _SUBSET_PREFIX.sub("", str(raw.get("fontname", "")))
    return Word(
        text=str(raw["text"]),
        x0=float(raw["x0"]),
        x1=float(raw["x1"]),
        top=float(raw["top"]),
        bottom=float(raw["bottom"]),
        size=float(raw.get("size") or 0.0),
        bold=bool(_BOLD.search(font)),
        symbolic=bool(_SYMBOLIC.search(font)),
    )


def _letters(words: list[Word]) -> int:
    return sum(ch.isalpha() for w in words for ch in w.text)


def extract_pdf(data: bytes, limits: Limits, deadline: Deadline, ocr: OcrEngine | None = None) -> Document:
    if not data.lstrip()[:5] == b"%PDF-":
        raise MalformedFile("missing %PDF- header")
    try:
        pdf = pdfplumber.open(io.BytesIO(data))
    except Exception as exc:
        # pdfplumber wraps pdfminer's own exceptions, so look through the wrapper.
        if isinstance(exc, PDFPasswordIncorrect) or any(
            isinstance(a, PDFPasswordIncorrect) for a in exc.args
        ):
            raise EncryptedFile("the PDF is password protected") from exc
        raise MalformedFile(f"not a readable PDF: {type(exc).__name__}") from exc

    with pdf:
        page_count = len(pdf.pages)
        if page_count == 0:
            raise MalformedFile("the PDF has no pages")
        if page_count > limits.max_pages:
            raise TooManyPages(f"{page_count} pages (limit {limits.max_pages})")
        infos: list[PageInfo] = []
        words_by_page: dict[int, list[Word]] = {}
        annotations: list[LinkAnnotation] = []
        for index, page in enumerate(pdf.pages, start=1):
            deadline.check(f"pdf page {index}")
            try:
                raw_words = page.extract_words(
                    extra_attrs=["fontname", "size"], keep_blank_chars=False, x_tolerance_ratio=0.2
                )
                if len(raw_words) > limits.max_words_per_page:
                    raise TooComplex(
                        f"page {index} has {len(raw_words)} words (limit {limits.max_words_per_page})"
                    )
                links = page.hyperlinks
            except TooComplex:
                raise
            except Exception as exc:
                raise MalformedFile(f"page {index} could not be read: {type(exc).__name__}") from exc
            infos.append(PageInfo(index, float(page.width), float(page.height)))
            words_by_page[index] = [_to_word(w) for w in raw_words]
            annotations += [
                LinkAnnotation(
                    index,
                    str(h["uri"]),
                    float(h["x0"]),
                    float(h["top"]),
                    float(h["x1"]),
                    float(h["bottom"]),
                )
                for h in links
                if h.get("uri")
            ]

    document = Document(
        kind=SourceKind.PDF,
        pages=tuple(infos),
        lines=[],
        annotations=tuple(annotations),
        extractor="pdfplumber",
    )
    blank = [n for n, ws in words_by_page.items() if _letters(ws) == 0]
    total_letters = sum(_letters(ws) for ws in words_by_page.values())
    if total_letters < _MIN_TEXT_LETTERS or len(blank) == page_count:
        if ocr is None:
            raise ScannedDocument(
                "the PDF has no text layer (a scan); supply an OCR engine to read it",
                pages=page_count,
            )
        blank = list(range(1, page_count + 1))
        words_by_page = {n: [] for n in blank}
    if blank and ocr is not None:
        try:
            recognised = ocr.read_pages(data, blank)
        except Exception as exc:
            raise OcrFailed(f"OCR engine failed: {type(exc).__name__}") from exc
        for number in blank:
            words_by_page[number] = list(recognised.get(number, ()))
        document.ocr_used = True
        document.extractor += "+ocr"
        blank = [n for n in blank if not words_by_page[n]]
        if not any(words_by_page.values()):
            raise OcrFailed("the OCR engine returned no text")
    if blank:
        document.notice("pdf_pages_without_text", f"pages with no text layer: {blank}")

    lines: list[Line] = []
    for info in infos:
        deadline.check(f"layout page {info.number}")
        lines += page_lines(words_by_page[info.number], info.number)
        if len(lines) > limits.max_lines:
            raise TooComplex(f"more than {limits.max_lines} lines")
    document.lines = lines
    return document
