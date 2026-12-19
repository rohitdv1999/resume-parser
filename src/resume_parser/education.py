"""Education entries: institution, degree, field of study, dates, GPA."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from .dates import DateHit, find_dates
from .experience import date_range_of
from .headers import split_header_line, strip_dates
from .layout.glyphs import join_wrapped
from .model import Line
from .policy import Policy
from .schema import DateRange, Education, Field, evidence_of, make_field
from .vocab import DEGREE, INSTITUTION_WORDS

_GPA = re.compile(r"\bGPA\s*[:\-]?\s*(?P<v>\d(?:\.\d{1,2})?)(?:\s*/\s*(?P<of>\d(?:\.\d{1,2})?))?", re.I)
_FIELD_AFTER = re.compile(r"^\s*(?:in|of|:|-|–|—|,)?\s*(?P<f>[A-Z][A-Za-z&/ ]{2,60}?)\s*(?:[,(|\t]|$)")


@dataclass(slots=True)
class _Draft:
    institution: tuple[str, Line] | None = None
    degree: tuple[str, Line] | None = None
    subject: tuple[str, Line] | None = None
    dates: tuple[DateHit, Line] | None = None
    gpa: tuple[str, Line] | None = None
    details: list[Line] = field(default_factory=list)


def _scan(draft: _Draft, line: Line) -> tuple[bool, bool, bool]:
    """Fold one header line into ``draft``.

    Returns ``(has institution, has degree, has anything else recognisable)``.
    """
    residual, hits = strip_dates(line.text)
    other = bool(hits)
    if hits and draft.dates is None:
        draft.dates = (hits[0], line)
    gpa = _GPA.search(residual)
    if gpa:
        other = True
    if gpa and draft.gpa is None:
        value = gpa.group("v") + (f"/{gpa.group('of')}" if gpa.group("of") else "")
        draft.gpa = (value, line)
    residual = _GPA.sub("\t", residual)
    found_institution = found_degree = False
    segments, _ = split_header_line(residual, 0)
    for segment in segments:
        degree = DEGREE.search(segment.text)
        if degree is not None and draft.degree is None:
            found_degree = True
            draft.degree = (degree.group().strip(), line)
            tail = _FIELD_AFTER.match(segment.text[degree.end() :])
            if tail and draft.subject is None:
                draft.subject = (tail.group("f").strip(), line)
        elif degree is None and segment.kind == "institution" and draft.institution is None:
            found_institution = True
            draft.institution = (segment.text, line)
        elif segment.kind == "institution":
            found_institution = True
    return found_institution, found_degree, other


def _mentions_institution(text: str) -> bool:
    return any(w.lower().strip(",.") in INSTITUTION_WORDS for w in text.split())


def _is_orphan(previous: Line, line: Line) -> bool:
    """``University`` alone on a line: the end of a school name that wrapped in a narrow column."""
    words = line.text.split()
    return (
        len(words) == 1
        and words[0].lower() in INSTITUTION_WORDS
        and words[0][:1].isupper()
        and not previous.bullet
        and previous.column == line.column
        and not _mentions_institution(previous.text)
        and previous.text.rstrip()[-1:].isalpha()
        and previous.text.split()[-1][:1].isupper()
        and not _GPA.search(previous.text)
        and not find_dates(previous.text)
        and not DEGREE.fullmatch(previous.text.strip())
    )


def _join_orphans(lines: Sequence[Line]) -> list[Line]:
    out: list[Line] = []
    for line in lines:
        if out and _is_orphan(out[-1], line):
            end_page, end_number = line.last
            head = out[-1]
            out[-1] = replace(
                head,
                raw=f"{head.raw}\n{line.raw}",
                text=join_wrapped(head.text, line.text),
                x1=line.x1,
                bottom=line.bottom,
                end_page=end_page,
                end_number=end_number,
            )
        else:
            out.append(line)
    return out


def parse_education(lines: Sequence[Line], policy: Policy) -> list[Education]:
    drafts: list[_Draft] = []
    current: _Draft | None = None
    for line in _join_orphans(lines):
        if line.bullet or len(line.text.split()) >= 14:
            if current is not None:
                current.details.append(line)
            continue
        has_institution, has_degree, other = _scan(_Draft(), line)
        starts_new = current is None or (
            (has_institution and current.institution is not None)
            or (has_degree and current.degree is not None and current.institution is not None)
        )
        if starts_new:
            current = _Draft()
            drafts.append(current)
        assert current is not None
        _scan(current, line)
        if not (has_institution or has_degree or other):
            current.details.append(line)

    out: list[Education] = []
    for d in drafts:
        institution = _text(policy, "education.institution", d.institution, 0.9)
        degree = _text(policy, "education.degree", d.degree, 0.9)
        if institution is None and degree is None:
            continue
        subject = _text(policy, "education.field_of_study", d.subject, 0.75)
        gpa = _text(policy, "education.gpa", d.gpa, 0.95)
        dates: Field[DateRange] | None = None
        if d.dates is not None:
            hit, line = d.dates
            as_range = date_range_of(hit)
            if not hit.is_range and not hit.first.season:
                as_range = DateRange(None, hit.first.label(), False, hit.precision)
            dates = policy.admit(
                "education.dates",
                make_field(as_range, 0.9, evidence_of([line], line.text[hit.start : hit.end])),
            )
        details = tuple(make_field(x.text, 0.85, evidence_of([x])) for x in d.details)
        out.append(Education(institution, degree, subject, dates, gpa, details))
    return out


def _text(policy: Policy, name: str, item: tuple[str, Line] | None, confidence: float) -> Field[str] | None:
    if item is None:
        return None
    text, line = item
    return policy.admit(name, make_field(text, confidence, evidence_of([line], text)))
