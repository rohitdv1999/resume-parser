"""A medium-independent description of a résumé page: headings, entries, bullets.

The same composed blocks are written as PDF, DOCX and plain text, so the layouts
differ only in how they *draw* the content, never in what the content is.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .truth import Truth, TruthEducation, TruthRole, month_label

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")  # fmt: skip


@dataclass(frozen=True, slots=True)
class Heading:
    text: str


@dataclass(frozen=True, slots=True)
class EntryLine:
    left: str
    right: str | None = None
    weight: str = "plain"  # bold | italic | plain


@dataclass(frozen=True, slots=True)
class Entry:
    lines: tuple[EntryLine, ...]


@dataclass(frozen=True, slots=True)
class Bullet:
    text: str


@dataclass(frozen=True, slots=True)
class Para:
    text: str


@dataclass(frozen=True, slots=True)
class Plain:
    text: str


@dataclass(frozen=True, slots=True)
class Contact:
    """The name and the contact items, each item already formatted."""

    name: str
    items: tuple[str, ...]
    #: ``(label, url)`` items drawn as hyperlinks where the medium supports it.
    labelled_links: tuple[tuple[str, str], ...] = ()


Block = Heading | Entry | Bullet | Para | Plain


@dataclass(slots=True)
class Composed:
    contact: Contact
    sections: dict[str, list[Block]] = field(default_factory=dict)


def fmt_month(index: int, style: str) -> str:
    year, month = index // 12, index % 12 + 1
    return {
        "mon": f"{MONTHS[month - 1][:3]} {year}",
        "month": f"{MONTHS[month - 1]} {year}",
        "mm": f"{month:02d}/{year}",
        "iso": f"{year}-{month:02d}",
    }[style]


def fmt_range(role: TruthRole, truth: Truth) -> str:
    style = truth.style
    if role.precision == "season":
        return f"{role.season} {role.start // 12}"
    if role.precision == "year":
        end = style["present"] if role.end is None else str(role.end // 12)
        return f"{role.start // 12}{style['dash']}{end}"
    end = style["present"] if role.end is None else fmt_month(role.end, style["date"])
    return f"{fmt_month(role.start, style['date'])}{style['dash']}{end}"


def expected_dates(role: TruthRole) -> tuple[str, str | None, bool, str]:
    """``(start, end, current, precision)`` exactly as the parser reports them."""
    if role.precision == "year":
        end = None if role.end is None else str(role.end // 12)
        return str(role.start // 12), end, role.end is None, "year"
    end = None if role.end is None else month_label(role.end)
    return month_label(role.start), end, role.end is None, role.precision


def _role_header(role: TruthRole, truth: Truth, grouped: bool) -> list[EntryLine]:
    dates = fmt_range(role, truth)
    order = truth.style["order"]
    place = role.location
    if grouped:
        return [EntryLine(role.title, dates, "italic")]
    if order == "title_first":
        lines = [EntryLine(f"{role.title}, {role.company}", dates, "bold")]
        if place:
            lines.append(EntryLine(place))
        return lines
    if order == "company_first":
        return [EntryLine(role.company, place, "bold"), EntryLine(role.title, dates, "italic")]
    if order == "stacked":
        second = f"{role.company} | {place}" if place else role.company
        return [EntryLine(role.title, None, "bold"), EntryLine(second, dates)]
    lines = [EntryLine(f"{role.title} at {role.company} ({dates})", None, "bold")]
    if place:
        lines.append(EntryLine(place))
    return lines


def _experience(truth: Truth) -> list[Block]:
    blocks: list[Block] = []
    order = truth.style["order"]
    previous: TruthRole | None = None
    for role in truth.roles:
        grouped = (
            order in ("company_first", "stacked")
            and previous is not None
            and previous.company == role.company
            and role.precision != "season"
        )
        lines = _role_header(role, truth, grouped)
        blocks.append(Entry(tuple(lines)))
        blocks.extend(Bullet(b) for b in role.bullets)
        previous = role
    return blocks


def _education(truth: Truth, rng: random.Random) -> list[Block]:
    blocks: list[Block] = []
    two_lines = rng.random() < 0.5
    for edu in truth.education:
        dates = edu_dates_text(edu)
        degree = edu.degree if not edu.field_of_study else f"{edu.degree} in {edu.field_of_study}"
        gpa = f"GPA: {edu.gpa}" if edu.gpa else None
        if two_lines:
            lines = [EntryLine(edu.institution, dates, "bold"), EntryLine(degree)]
            if gpa:
                lines.append(EntryLine(gpa))
        else:
            lines = [EntryLine(f"{degree}, {edu.institution}", dates, "bold")]
            if gpa:
                lines.append(EntryLine(gpa))
        blocks.append(Entry(tuple(lines)))
    return blocks


def edu_dates_text(edu: TruthEducation) -> str:
    if edu.start_year:
        return f"{edu.start_year} – {edu.end_year}"
    if edu.end_month:
        return f"{MONTHS[edu.end_month - 1]} {edu.end_year}"
    return str(edu.end_year)


def expected_edu_dates(edu: TruthEducation) -> tuple[str | None, str]:
    if edu.start_year:
        return str(edu.start_year), str(edu.end_year)
    if edu.end_month:
        return None, f"{edu.end_year}-{edu.end_month:02d}"
    return None, str(edu.end_year)


def _skills(truth: Truth, rng: random.Random, form: str) -> list[Block]:
    items = list(truth.skills_listed) + list(truth.skills_unknown)
    rng.shuffle(items)
    if form == "labelled":
        labels = ("Languages", "Frameworks", "Cloud & Tools", "Data")
        size = max(2, len(items) // 3)
        chunks = [items[i : i + size] for i in range(0, len(items), size)]
        return [Plain(f"{labels[i % len(labels)]}: {', '.join(c)}") for i, c in enumerate(chunks)]
    if form == "stacked":
        return [Plain(item) for item in items]
    return [Plain(", ".join(items))]


def _certs(truth: Truth) -> list[Block]:
    out: list[Block] = []
    for cert in truth.certs:
        form = truth.style["cert"]
        if form == "dash":
            out.append(Bullet(f"{cert.name} – {cert.issuer} ({cert.year})"))
        elif form == "comma":
            out.append(Bullet(f"{cert.name}, {cert.issuer}, {cert.year}"))
        else:
            out.append(Bullet(f"{cert.name} | {cert.year}"))
    return out


def _projects(truth: Truth) -> list[Block]:
    out: list[Block] = []
    for project in truth.projects:
        out.append(Entry((EntryLine(f"{project.name} | {', '.join(project.technologies)}", None, "bold"),)))
        out.extend(Bullet(b) for b in project.bullets)
    return out


def compose(truth: Truth) -> Composed:
    """Turn ground truth into blocks. Randomness is re-seeded from the truth so it is reproducible."""
    rng = random.Random(truth.seed * 7919 + 11)
    style = truth.style
    labelled: tuple[tuple[str, str], ...] = ()
    items = [truth.location, truth.email, truth.phone]
    if style.get("link_label") == "yes":
        labelled = (("LinkedIn", truth.linkedin),)
        items.append(truth.github)
    else:
        items += [truth.linkedin.removeprefix("https://www."), truth.github]
    rng.shuffle(items)
    names = {
        "summary": ("Summary", "Professional Summary", "Profile")[int(style["headings"])],
        "experience": ("Experience", "Work Experience", "Professional Experience")[int(style["headings"])],
        "education": "Education",
        "skills": ("Skills", "Technical Skills", "Core Competencies")[int(style["headings"])],
        "certifications": ("Certifications", "Licenses & Certifications", "Certifications")[
            int(style["headings"])
        ],
        "projects": ("Projects", "Personal Projects", "Selected Projects")[int(style["headings"])],
    }
    composed = Composed(Contact(truth.name, tuple(items), labelled))
    sections = composed.sections
    sections["summary"] = [Heading(names["summary"]), Para(truth.summary)]
    sections["experience"] = [Heading(names["experience"]), *_experience(truth)]
    sections["education"] = [Heading(names["education"]), *_education(truth, rng)]
    sections["skills"] = [Heading(names["skills"]), *_skills(truth, rng, style["skills"])]
    if truth.certs:
        sections["certifications"] = [Heading(names["certifications"]), *_certs(truth)]
    if truth.projects:
        sections["projects"] = [Heading(names["projects"]), *_projects(truth)]
    return composed
