"""Typed errors.

Every way the parser can refuse a file has its own class and a stable ``code``,
so a caller (the CLI, the HTTP endpoint, a batch job) can branch on the code
instead of matching message text. A refusal is always preferable to a quietly
empty résumé: an empty result is indistinguishable from "this person has no
experience", which is the worst thing a parser can claim.
"""

from __future__ import annotations


class ResumeParserError(Exception):
    """Base class. ``code`` is stable and safe to expose to API clients."""

    code = "parse_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class UnsupportedFormat(ResumeParserError):
    code = "unsupported_format"


class EmptyFile(ResumeParserError):
    code = "empty_file"


class FileTooLarge(ResumeParserError):
    code = "file_too_large"


class TooManyPages(ResumeParserError):
    code = "too_many_pages"


class TooComplex(ResumeParserError):
    """More words, lines or archive bytes than a résumé can plausibly hold."""

    code = "too_complex"


class MalformedFile(ResumeParserError):
    code = "malformed_file"


class EncryptedFile(ResumeParserError):
    code = "encrypted_file"


class ParseTimeout(ResumeParserError):
    code = "timeout"


class ScannedDocument(ResumeParserError):
    """The PDF has pages but no text layer; only OCR can read it.

    Raised instead of returning an empty résumé. Supply an
    :class:`~resume_parser.extract.ocr.OcrEngine` to read such files.
    """

    code = "scanned_document"

    def __init__(self, message: str, *, pages: int) -> None:
        super().__init__(message)
        self.pages = pages


class OcrFailed(ResumeParserError):
    code = "ocr_failed"
