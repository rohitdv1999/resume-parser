"""The pipeline: bytes in, :class:`~resume_parser.schema.Resume` out.

    extract -> layout -> sections -> entities -> timeline -> conservation

Every stage is a pure function of its input. There is no clock, no randomness
and no network, and nothing iterates over an unordered collection when it builds
output, so the same bytes always produce the same JSON.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import conservation
from .contact import parse_contact
from .education import parse_education
from .experience import Role, parse_experience
from .extract import OcrEngine, extract_document
from .layout import prepare_lines
from .limits import Deadline, Limits
from .misc_sections import parse_certifications, parse_projects, parse_summary
from .model import Document, Line
from .policy import Policy
from .schema import (
    PARSER_VERSION,
    Certification,
    Education,
    Notice,
    Resume,
    SourceInfo,
)
from .sections import Section, split_sections
from .skills import parse_skills
from .timeline import summarise


@dataclass(frozen=True, slots=True)
class ParseOptions:
    #: Fields below this confidence are withheld, not emitted.
    min_confidence: float = 0.5
    #: What "Present" means. ``None`` uses the latest date in the file itself.
    as_of: date | None = None


def parse_document(document: Document, sha256: str, options: ParseOptions, deadline: Deadline) -> Resume:
    lines: list[Line] = prepare_lines(document)
    deadline.check("sections")
    sections = split_sections(lines)
    policy = Policy(options.min_confidence)
    by_key = {ln.key: ln for ln in lines}

    contact = parse_contact(sections, document.annotations, by_key, policy)
    deadline.check("entities")

    def body(kind: str) -> list[Section]:
        return [s for s in sections if s.kind == kind]

    summary_lines = [ln for s in body("summary") for ln in s.body]
    summary = parse_summary(summary_lines, policy)

    roles: list[Role] = []
    for section in body("experience"):
        roles += parse_experience(section.body, policy)
    education: list[Education] = []
    for section in body("education"):
        education += parse_education(section.body, policy)
    certifications: list[Certification] = []
    for section in body("certifications"):
        certifications += parse_certifications(section.body, policy)
    projects = [p for s in body("projects") for p in parse_projects(s.body, policy)]
    skills = parse_skills(sections, policy)
    deadline.check("timeline")
    experience_summary = summarise(roles, options.as_of)

    notices = [Notice(c, m) for c, m in document.notices]
    if not body("experience"):
        notices.append(Notice("no_experience_section", "no section was recognised as experience"))

    draft = Resume(
        parser_version=PARSER_VERSION,
        source=SourceInfo(
            document.kind.value, len(document.pages), document.extractor, sha256, document.ocr_used
        ),
        contact=contact,
        summary=summary,
        skills=skills,
        experience=tuple(r.entry for r in roles),
        experience_summary=experience_summary,
        education=tuple(education),
        certifications=tuple(certifications),
        projects=tuple(projects),
        sections=tuple(s.info for s in sections if s.info is not None),
        conservation=conservation.check(document, sections, None, ()),
        withheld=tuple(policy.withheld),
        notices=tuple(notices),
    )
    report = conservation.check(document, sections, draft, policy.withheld)
    return Resume(**{**{f: getattr(draft, f) for f in draft.__dataclass_fields__}, "conservation": report})


def parse_bytes(
    data: bytes,
    filename: str | None = None,
    *,
    limits: Limits | None = None,
    options: ParseOptions | None = None,
    ocr: OcrEngine | None = None,
) -> Resume:
    """Parse one résumé. Raises a :class:`~resume_parser.errors.ResumeParserError` subclass."""
    limits = limits or Limits()
    options = options or ParseOptions()
    deadline = Deadline(limits.max_seconds)
    document = extract_document(data, filename, limits, deadline, ocr)
    return parse_document(document, hashlib.sha256(data).hexdigest(), options, deadline)


def parse_file(
    path: str | Path,
    *,
    limits: Limits | None = None,
    options: ParseOptions | None = None,
    ocr: OcrEngine | None = None,
) -> Resume:
    target = Path(path)
    return parse_bytes(target.read_bytes(), target.name, limits=limits, options=options, ocr=ocr)
