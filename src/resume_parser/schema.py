"""The output contract.

Every extracted value is a :class:`Field`: the value, a confidence in [0, 1] and
the evidence it came from. A consumer never has to trust a value on faith; it can
read the exact source text, or throw away anything below a confidence it likes.

Confidence is a heuristic score (how many independent signals agreed), not a
calibrated probability. ``resume-parse eval`` reports how well it ranks correct
fields above wrong ones, which is the only property it is claimed to have.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from .model import Line

PARSER_VERSION = "0.1.0"


@dataclass(frozen=True, slots=True)
class Evidence:
    """Where a value came from: ``page``/``line`` through ``end_page``/``end_line``.

    ``text`` is the exact source text of those lines (joined with newlines);
    ``match`` is the fragment of it the value was read from, when that is
    narrower than the whole line.
    """

    page: int
    line: int
    end_page: int
    end_line: int
    text: str
    match: str | None = None


def evidence_of(lines: Sequence[Line], match: str | None = None) -> Evidence:
    first, last = lines[0], lines[-1]
    end_page, end_line = last.last
    return Evidence(
        page=first.page,
        line=first.number,
        end_page=end_page,
        end_line=end_line,
        text="\n".join(line.raw for line in lines),
        match=match,
    )


@dataclass(frozen=True, slots=True)
class Field[T]:
    value: T
    confidence: float
    evidence: tuple[Evidence, ...]


def make_field[T](value: T, confidence: float, *evidence: Evidence) -> Field[T]:
    return Field(value, round(max(0.0, min(1.0, confidence)), 2), tuple(evidence))


@dataclass(frozen=True, slots=True)
class Link:
    url: str
    kind: str  # linkedin | github | portfolio | other


@dataclass(frozen=True, slots=True)
class DateRange:
    """A date range as written. ``start``/``end`` are ``YYYY-MM`` or ``YYYY``."""

    start: str | None
    end: str | None
    current: bool
    precision: str  # month | year | season


@dataclass(frozen=True, slots=True)
class Contact:
    name: Field[str] | None
    emails: tuple[Field[str], ...]
    phones: tuple[Field[str], ...]
    links: tuple[Field[Link], ...]
    location: Field[str] | None


@dataclass(frozen=True, slots=True)
class Skill:
    name: str
    #: In the built-in taxonomy, or an unrecognised item read from a skills list.
    known: bool
    #: Listed in a skills section, or only mentioned in running text.
    origin: str  # listed | mentioned


@dataclass(frozen=True, slots=True)
class Experience:
    title: Field[str] | None
    company: Field[str] | None
    location: Field[str] | None
    dates: Field[DateRange] | None
    bullets: tuple[Field[str], ...]
    description: Field[str] | None


@dataclass(frozen=True, slots=True)
class Education:
    institution: Field[str] | None
    degree: Field[str] | None
    field_of_study: Field[str] | None
    dates: Field[DateRange] | None
    gpa: Field[str] | None
    details: tuple[Field[str], ...]


@dataclass(frozen=True, slots=True)
class Certification:
    name: Field[str]
    issuer: Field[str] | None
    date: Field[DateRange] | None


@dataclass(frozen=True, slots=True)
class Project:
    name: Field[str]
    technologies: tuple[Field[str], ...]
    links: tuple[Field[Link], ...]
    dates: Field[DateRange] | None
    bullets: tuple[Field[str], ...]
    description: Field[str] | None


@dataclass(frozen=True, slots=True)
class Gap:
    """A stretch with no role, between two roles (indices into ``experience``)."""

    start: str
    end: str
    months: int
    after: int
    before: int


@dataclass(frozen=True, slots=True)
class Overlap:
    start: str
    end: str
    months: int
    first: int
    second: int


@dataclass(frozen=True, slots=True)
class ExperienceSummary:
    """Total experience with overlapping roles counted once."""

    total_months: int
    total_years: float
    approximate: bool
    as_of: str | None
    as_of_source: str  # argument | document | none
    gaps: tuple[Gap, ...]
    overlaps: tuple[Overlap, ...]
    #: Roles left out of the total (no usable dates), as indices into ``experience``.
    excluded: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class SectionInfo:
    kind: str
    title: str
    page: int
    line: int
    score: float
    signals: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LineRecord:
    page: int
    line: int
    text: str
    reason: str
    section: str | None = None


@dataclass(frozen=True, slots=True)
class Conservation:
    """Every source line, accounted for.

    A line is *assigned* when some field cites it, *removed* when it was page
    furniture, and *unassigned* otherwise. ``unassigned`` is the list a reviewer
    reads to find content the parser saw and did not use.
    """

    total_lines: int
    assigned_lines: int
    removed: tuple[LineRecord, ...]
    unassigned: tuple[LineRecord, ...]
    unassigned_char_ratio: float


@dataclass(frozen=True, slots=True)
class Withheld:
    """A value the parser found but would not emit (confidence below the floor)."""

    field: str
    value: str
    confidence: float
    reason: str
    evidence: Evidence


@dataclass(frozen=True, slots=True)
class Notice:
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class SourceInfo:
    kind: str
    pages: int
    extractor: str
    sha256: str
    ocr_used: bool


@dataclass(frozen=True, slots=True)
class Resume:
    parser_version: str
    source: SourceInfo
    contact: Contact
    summary: Field[str] | None
    skills: tuple[Field[Skill], ...]
    experience: tuple[Experience, ...]
    experience_summary: Field[ExperienceSummary] | None
    education: tuple[Education, ...]
    certifications: tuple[Certification, ...]
    projects: tuple[Project, ...]
    sections: tuple[SectionInfo, ...]
    conservation: Conservation
    withheld: tuple[Withheld, ...] = field(default=())
    notices: tuple[Notice, ...] = field(default=())
