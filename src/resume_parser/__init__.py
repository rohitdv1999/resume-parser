"""resume-parser: deterministic résumé parsing with evidence for every field."""

from __future__ import annotations

from .errors import (
    EmptyFile,
    EncryptedFile,
    FileTooLarge,
    MalformedFile,
    OcrFailed,
    ParseTimeout,
    ResumeParserError,
    ScannedDocument,
    TooComplex,
    TooManyPages,
    UnsupportedFormat,
)
from .limits import Limits
from .parser import ParseOptions, parse_bytes, parse_file
from .schema import PARSER_VERSION, Resume
from .serialize import to_json, to_jsonable

__version__ = PARSER_VERSION

__all__ = [
    "EmptyFile",
    "EncryptedFile",
    "FileTooLarge",
    "Limits",
    "MalformedFile",
    "OcrFailed",
    "ParseOptions",
    "ParseTimeout",
    "Resume",
    "ResumeParserError",
    "ScannedDocument",
    "TooComplex",
    "TooManyPages",
    "UnsupportedFormat",
    "parse_bytes",
    "parse_file",
    "to_json",
    "to_jsonable",
]
