"""The smaller sections: summary, certifications and projects."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from .contact import _URL, _clean_url, link_kind
from .dates import find_dates
from .experience import date_range_of, evidence_runs, is_prose
from .headers import split_header_line, strip_dates
from .layout.glyphs import join_wrapped
from .model import Line
from .policy import Policy
from .schema import Certification, DateRange, Field, Link, Project, evidence_of, make_field
from .skills import find_skills
from .vocab import ISSUERS

_SEG = re.compile(r"\t+|\s+[|•·]\s+|\s+[–—―‒-]\s+|,\s+|\s*[()]\s*")


def parse_summary(lines: Sequence[Line], policy: Policy) -> Field[str] | None:
    if not lines:
        return None
    text = ""
    for line in lines:
        text = join_wrapped(text, line.text) if text else line.text
    return policy.admit("summary", make_field(text, 0.9, *evidence_runs(lines)))


_ORG_WORDS = frozenset(
    {"academy", "association", "board", "college", "council", "foundation", "institute",
     "society", "university", "school"}
)  # fmt: skip


def _is_issuer(part: str, known: dict[str, str]) -> bool:
    """A listed issuer, or a short capitalised phrase naming an organisation."""
    if part.lower() in known:
        return True
    words = part.split()
    return len(words) <= 4 and any(w.lower() in _ORG_WORDS for w in words) and part[:1].isupper()


def parse_certifications(lines: Sequence[Line], policy: Policy) -> list[Certification]:
    out: list[Certification] = []
    issuers = {i.lower(): i for i in ISSUERS}
    for line in lines:
        if len(line.text.split()) > 16:
            continue
        residual, hits = strip_dates(line.text)
        parts = [p.strip() for p in _SEG.split(residual) if p.strip()]
        if not parts:
            continue
        name_parts: list[str] = []
        issuer: str | None = None
        for part in parts:
            if issuer is None and name_parts and _is_issuer(part, issuers):
                issuer = issuers.get(part.lower(), part)
            else:
                name_parts.append(part)
        name = " – ".join(name_parts)
        found = policy.admit("certifications.name", make_field(name, 0.85, evidence_of([line], name)))
        if found is None:
            continue
        date: Field[DateRange] | None = None
        if hits:
            hit = hits[0]
            value = date_range_of(hit)
            if not hit.is_range:
                value = DateRange(None, hit.first.label(), False, hit.precision)
            date = make_field(value, 0.9, evidence_of([line], line.text[hit.start : hit.end]))
        out.append(
            Certification(
                found,
                make_field(issuer, 0.85, evidence_of([line], issuer)) if issuer else None,
                date,
            )
        )
    return out


@dataclass(slots=True)
class _Project:
    head: Line
    extra_headers: list[Line] = field(default_factory=list)
    bullets: list[Line] = field(default_factory=list)
    prose: list[Line] = field(default_factory=list)


def parse_projects(lines: Sequence[Line], policy: Policy) -> list[Project]:
    drafts: list[_Project] = []
    for line in lines:
        hits = find_dates(line.text)
        if line.bullet:
            if drafts:
                drafts[-1].bullets.append(line)
        elif is_prose(line, hits) or len(line.text.split()) > 14:
            if drafts:
                drafts[-1].prose.append(line)
        elif (
            drafts
            and not (drafts[-1].bullets or drafts[-1].prose)
            and (find_skills(line.text, in_list=True) or _URL.search(line.text))
        ):
            drafts[-1].extra_headers.append(line)
        else:
            drafts.append(_Project(line))

    out: list[Project] = []
    for draft in drafts:
        residual, hits = strip_dates(draft.head.text)
        segments, _ = split_header_line(_URL.sub("\t", residual), 0)
        name_text = re.split(r"\t+|\s+[|•·]\s+|\s+[–—―‒-]\s+|:\s+", _URL.sub("\t", residual))[0].strip(" ,;:")
        if not name_text and segments:
            name_text = segments[0].text
        has_body = bool(draft.bullets or draft.prose)
        name = policy.admit(
            "projects.name",
            make_field(name_text, 0.8 if has_body else 0.55, evidence_of([draft.head], name_text))
            if name_text
            else None,
        )
        if name is None:
            continue
        header_lines = [draft.head, *draft.extra_headers]
        technologies: list[Field[str]] = []
        seen: set[str] = set()
        for h in header_lines:
            tail = h.text if h is not draft.head else h.text[len(name_text) :]
            for skill in find_skills(tail, in_list=True):
                if skill.name.lower() not in seen:
                    seen.add(skill.name.lower())
                    technologies.append(
                        make_field(skill.name, 0.9, evidence_of([h], tail[skill.start : skill.end]))
                    )
        links = tuple(
            make_field(Link(_clean_url(m.group()), link_kind(m.group())), 0.95, evidence_of([h], m.group()))
            for h in header_lines
            for m in _URL.finditer(h.text)
        )
        dates: Field[DateRange] | None = None
        if hits:
            hit = hits[0]
            dates = make_field(
                date_range_of(hit),
                0.9,
                evidence_of([draft.head], draft.head.text[hit.start : hit.end]),
            )
        description = None
        if draft.prose:
            text = ""
            for p in draft.prose:
                text = join_wrapped(text, p.text) if text else p.text
            description = make_field(text, 0.9, *evidence_runs(draft.prose))
        out.append(
            Project(
                name,
                tuple(technologies),
                links,
                dates,
                tuple(make_field(b.text, 0.95, evidence_of([b])) for b in draft.bullets),
                description,
            )
        )
    return out
