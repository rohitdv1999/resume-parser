"""A human-readable rendering of a parse, with the evidence next to each value."""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from typing import Any

from .schema import DateRange, Evidence, Field, Resume


def _where(evidence: tuple[Evidence, ...]) -> str:
    if not evidence:
        return "no source"
    first = evidence[0]
    span = f"p{first.page} l{first.line}"
    if (first.end_page, first.end_line) != (first.page, first.line):
        span += (
            f"-{first.end_line}" if first.end_page == first.page else f"-p{first.end_page} l{first.end_line}"
        )
    return span


_MARKER = re.compile(r"^(?:\(cid:\d+\)|\S)\s+(?=\S)")


def _quote(evidence: tuple[Evidence, ...]) -> str:
    if not evidence:
        return ""
    first = evidence[0]
    text = (first.match or first.text).replace("\n", " / ")
    if first.match is None and text.startswith("(cid:"):
        text = _MARKER.sub("", text)
    return text if len(text) <= 72 else text[:69] + "..."


def _value(value: object) -> str:
    if isinstance(value, DateRange):
        start, end = value.start or "?", "present" if value.current else (value.end or "?")
        return f"{start} to {end} ({value.precision})"
    return str(value)


def _line(label: str, field: Field[Any] | None) -> Iterator[str]:
    if field is None:
        return
    yield (
        f"  {label:<13}{_value(field.value)}  [{field.confidence:.2f}, {_where(field.evidence)}]"
        f'  "{_quote(field.evidence)}"'
    )


def _lines(pairs: Sequence[tuple[str, Field[Any] | None]]) -> Iterator[str]:
    for label, field in pairs:
        yield from _line(label, field)


def explain(resume: Resume) -> str:
    out: list[str] = []
    src = resume.source
    out.append(
        f"{src.kind} · {src.pages} page(s) · extractor {src.extractor} · parser {resume.parser_version}"
    )
    for notice in resume.notices:
        out.append(f"note [{notice.code}]: {notice.message}")

    out.append("\nCONTACT")
    c = resume.contact
    out += _line("name", c.name)
    for email in c.emails:
        out += _line("email", email)
    for phone in c.phones:
        out += _line("phone", phone)
    for link in c.links:
        out += _line(link.value.kind, Field(link.value.url, link.confidence, link.evidence))
    out += _line("location", c.location)

    if resume.summary:
        out.append("\nSUMMARY")
        out += _line("summary", resume.summary)

    out.append("\nEXPERIENCE")
    for e in resume.experience:
        out.append("")
        out += _lines(
            [("title", e.title), ("company", e.company), ("location", e.location), ("dates", e.dates)]
        )
        for b in e.bullets:
            out += _line("-", b)
    if not resume.experience:
        out.append("  (none found)")
    summary = resume.experience_summary
    if summary:
        t = summary.value
        approx = "approximately " if t.approximate else ""
        out.append(
            f"\n  total: {approx}{t.total_months} months ({t.total_years} years), "
            f"as of {t.as_of} [{t.as_of_source}]"
        )
        for g in t.gaps:
            out.append(f"  gap: {g.start} to {g.end} ({g.months} months)")
        for o in t.overlaps:
            out.append(f"  overlap: {o.start} to {o.end} ({o.months} months)")

    out.append("\nEDUCATION")
    for ed in resume.education:
        out.append("")
        out += _lines(
            [
                ("institution", ed.institution),
                ("degree", ed.degree),
                ("field", ed.field_of_study),
                ("dates", ed.dates),
                ("gpa", ed.gpa),
            ]
        )
    if not resume.education:
        out.append("  (none found)")

    if resume.certifications:
        out.append("\nCERTIFICATIONS")
        for cert in resume.certifications:
            out += _line("name", cert.name)
            out += _line("issuer", cert.issuer)
            out += _line("date", cert.date)
    if resume.projects:
        out.append("\nPROJECTS")
        for p in resume.projects:
            out += _line("name", p.name)
            for tech in p.technologies:
                out += _line("tech", tech)

    out.append("\nSKILLS")
    for origin in ("listed", "mentioned"):
        names = [f.value.name for f in resume.skills if f.value.origin == origin]
        if names:
            out.append(f"  {origin}: " + ", ".join(names))

    k = resume.conservation
    out.append(
        f"\nCONSERVATION  {k.assigned_lines}/{k.total_lines} lines used, "
        f"{len(k.removed)} removed as page furniture, "
        f"{len(k.unassigned)} unassigned ({k.unassigned_char_ratio:.1%} of characters)"
    )
    for rec in k.unassigned:
        out.append(f'  p{rec.page} l{rec.line}  {rec.reason}  "{rec.text[:70]}"')
    for w in resume.withheld:
        out.append(f'withheld {w.field}: "{w.value[:50]}" ({w.confidence:.2f}, {w.reason})')
    return "\n".join(out)
