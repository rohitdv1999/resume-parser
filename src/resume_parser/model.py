"""The normalized page model every extractor produces and every parser reads.

PDF, DOCX and plain text look nothing alike on disk. After extraction they are
all the same thing: an ordered list of :class:`Line` objects, each carrying its
text, where it sat, and how it was styled. Everything downstream (sections,
entities, evidence) is written once against this model.

Line numbers are assigned *after* reading order is decided, so line 7 on page 1
is the seventh line a person would read, even in a two-column layout. That is
what makes evidence checkable: ``resume-parse --lines`` prints the same numbers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class SourceKind(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    TEXT = "text"


@dataclass(frozen=True, slots=True)
class Word:
    """One word of a PDF text layer, in points from the top-left corner."""

    text: str
    x0: float
    x1: float
    top: float
    bottom: float
    size: float
    bold: bool
    #: True when the glyph comes from a symbol or dingbat font (bullets live there).
    symbolic: bool = False


@dataclass(frozen=True, slots=True)
class PageInfo:
    number: int
    width: float
    height: float


@dataclass(frozen=True, slots=True)
class Line:
    """One logical line of a résumé.

    ``raw`` is the text exactly as extracted. ``text`` is the same line after
    glyph repair and with any bullet marker removed (``bullet`` records that it
    was there). After bullet-wrap merging a line can span several source lines;
    ``end_page``/``end_number`` then point at the last of them and ``raw`` joins
    them with newlines.
    """

    page: int
    number: int
    raw: str
    text: str
    bullet: bool = False
    x0: float = 0.0
    x1: float = 0.0
    top: float = 0.0
    bottom: float = 0.0
    size: float | None = None
    bold: bool = False
    #: Empty space above this line, in points (PDF/DOCX) or 12 per blank line (text).
    gap_before: float = 0.0
    #: The source marked this paragraph as a heading (DOCX heading styles).
    heading_style: bool = False
    #: Path of the column block this line was read from, e.g. "" or "0.1".
    column: str = ""
    end_page: int = 0
    end_number: int = 0

    @property
    def last(self) -> tuple[int, int]:
        return (self.end_page or self.page, self.end_number or self.number)

    @property
    def key(self) -> tuple[int, int]:
        return (self.page, self.number)


@dataclass(frozen=True, slots=True)
class LinkAnnotation:
    """A hyperlink the PDF carries outside its text layer."""

    page: int
    uri: str
    x0: float
    top: float
    x1: float
    bottom: float
    #: For formats without geometry (DOCX), the line the link text sits on.
    line: int | None = None


@dataclass(slots=True)
class Document:
    """The extraction result: physical lines plus what was set aside."""

    kind: SourceKind
    pages: tuple[PageInfo, ...]
    #: Physical lines in reading order, furniture included.
    lines: list[Line]
    #: Lines dropped as page furniture, keyed by (page, number) with the reason.
    removed: dict[tuple[int, int], str] = field(default_factory=dict)
    annotations: tuple[LinkAnnotation, ...] = ()
    notices: list[tuple[str, str]] = field(default_factory=list)
    extractor: str = ""
    ocr_used: bool = False

    def notice(self, code: str, message: str) -> None:
        self.notices.append((code, message))
