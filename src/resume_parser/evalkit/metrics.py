"""Scoring a parse against ground truth: precision, recall, content loss, confidence."""

from __future__ import annotations

import dataclasses
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from ..schema import Field, Resume
from .blocks import expected_dates, expected_edu_dates
from .truth import Truth, month_label

_PUNCTUATION = {
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',
}  # fmt: skip
_DASHES = str.maketrans(_PUNCTUATION)


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_DASHES).lower()
    return re.sub(r"\s+", " ", text).strip(" .,;:")


def norm_url(url: str) -> str:
    return re.sub(r"^(?:https?://)?(?:www\.)?|/+$", "", url.strip().lower())


@dataclass(slots=True)
class Counts:
    true_positive: int = 0
    false_positive: int = 0
    false_negative: int = 0

    @property
    def truth(self) -> int:
        return self.true_positive + self.false_negative

    @property
    def predicted(self) -> int:
        return self.true_positive + self.false_positive

    @property
    def precision(self) -> float:
        return self.true_positive / self.predicted if self.predicted else 1.0

    @property
    def recall(self) -> float:
        return self.true_positive / self.truth if self.truth else 1.0

    def add(self, other: Counts) -> None:
        self.true_positive += other.true_positive
        self.false_positive += other.false_positive
        self.false_negative += other.false_negative


@dataclass(slots=True)
class Scoreboard:
    fields: dict[str, Counts] = field(default_factory=lambda: defaultdict(Counts))
    by_layout: dict[str, dict[str, Counts]] = field(
        default_factory=lambda: defaultdict(lambda: defaultdict(Counts))
    )
    lost_chars: int = 0
    total_chars: int = 0
    unassigned_ratios: list[float] = field(default_factory=list)
    months_correct: int = 0
    months_total: int = 0
    correct_confidence: list[float] = field(default_factory=list)
    wrong_confidence: list[float] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    nondeterministic: list[str] = field(default_factory=list)

    def score(self, layout: str, name: str, predicted: dict[Any, float], truth: set[Any]) -> None:
        counts = Counts(
            true_positive=sum(1 for item in predicted if item in truth),
            false_positive=sum(1 for item in predicted if item not in truth),
            false_negative=sum(1 for item in truth if item not in predicted),
        )
        self.fields[name].add(counts)
        self.by_layout[layout][name].add(counts)
        for item, confidence in predicted.items():
            (self.correct_confidence if item in truth else self.wrong_confidence).append(confidence)


def _conf(field_: Field[Any] | None) -> float:
    return field_.confidence if field_ else 0.0


def _texts(obj: Any) -> list[str]:
    """Every string a parse emitted, for the content-loss check."""
    if isinstance(obj, str):
        return [obj]
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        if type(obj).__name__ in ("Evidence", "Conservation", "SourceInfo", "SectionInfo"):
            return []
        return [t for f in dataclasses.fields(obj) for t in _texts(getattr(obj, f.name))]
    if isinstance(obj, tuple | list):
        return [t for x in obj for t in _texts(x)]
    return []


def _role_key(role_dates: Field[Any] | None, index: int) -> str:
    return role_dates.value.start if role_dates and role_dates.value.start else f"?{index}"


def score_sample(board: Scoreboard, layout: str, truth: Truth, resume: Resume) -> None:
    def s(name: str, predicted: dict[Any, float], expected: set[Any]) -> None:
        board.score(layout, name, predicted, expected)

    c = resume.contact
    s("contact.name", {norm(c.name.value): c.name.confidence} if c.name else {}, {norm(truth.name)})
    s("contact.email", {e.value.lower(): e.confidence for e in c.emails}, {truth.email})

    def digits(value: str) -> str:
        return re.sub(r"\D", "", value)[-10:]

    s("contact.phone", {digits(p.value): p.confidence for p in c.phones}, {truth.phone_digits})
    s(
        "contact.links",
        {norm_url(link.value.url): link.confidence for link in c.links},
        {norm_url(truth.linkedin), norm_url(truth.github)},
    )
    s(
        "contact.location",
        {norm(c.location.value): c.location.confidence} if c.location else {},
        {norm(truth.location)},
    )
    s(
        "summary",
        {norm(resume.summary.value): resume.summary.confidence} if resume.summary else {},
        {norm(truth.summary)},
    )

    listed = {norm(f.value.name): f.confidence for f in resume.skills if f.value.origin == "listed"}
    s("skills.listed", listed, {norm(x) for x in (*truth.skills_listed, *truth.skills_unknown)})
    mentioned = {norm(f.value.name): f.confidence for f in resume.skills if f.value.origin == "mentioned"}
    s("skills.mentioned", mentioned, {norm(x) for x in truth.skills_mentioned})

    _score_experience(board, layout, truth, resume)
    _score_education(board, layout, truth, resume)

    certs = resume.certifications
    s(
        "certifications.name",
        {norm(x.name.value): x.name.confidence for x in certs},
        {norm(x.name) for x in truth.certs},
    )
    if truth.style["cert"] != "year":
        s(
            "certifications.issuer",
            {(norm(x.name.value), norm(x.issuer.value)): _conf(x.issuer) for x in certs if x.issuer},
            {(norm(x.name), norm(x.issuer)) for x in truth.certs},
        )
    s(
        "projects.name",
        {norm(p.name.value): p.name.confidence for p in resume.projects},
        {norm(p.name) for p in truth.projects},
    )
    s(
        "projects.technologies",
        {(norm(p.name.value), norm(t.value)): t.confidence for p in resume.projects for t in p.technologies},
        {(norm(p.name), norm(t)) for p in truth.projects for t in p.technologies},
    )

    wanted = {"summary", "experience", "education", "skills"}
    wanted |= {"certifications"} if truth.certs else set()
    wanted |= {"projects"} if truth.projects else set()
    found = {x.kind for x in resume.sections} - {"contact"}
    s("sections", {k: 1.0 for k in found if k != "other"}, wanted)

    summary = resume.experience_summary
    board.months_total += 1
    board.months_correct += int(summary is not None and summary.value.total_months == truth.total_months())
    gaps = {(month_label(a), month_label(b)): 1.0 for a, b in truth.gaps()}
    overlaps = {(month_label(a), month_label(b)): 1.0 for a, b in truth.overlaps()}
    s(
        "timeline.gaps",
        {(g.start, g.end): 1.0 for g in summary.value.gaps} if summary else {},
        set(gaps),
    )
    s(
        "timeline.overlaps",
        {(o.start, o.end): 1.0 for o in summary.value.overlaps} if summary else {},
        set(overlaps),
    )
    _score_loss(board, truth, resume)
    board.unassigned_ratios.append(resume.conservation.unassigned_char_ratio)


def _score_experience(board: Scoreboard, layout: str, truth: Truth, resume: Resume) -> None:
    t_keys = {expected_dates(r)[0]: r for r in truth.roles}
    pred = {_role_key(e.dates, i): e for i, e in enumerate(resume.experience)}
    board.score(layout, "experience.entries", dict.fromkeys(pred, 1.0), set(t_keys))
    board.score(
        layout,
        "experience.title",
        {(k, norm(e.title.value)): e.title.confidence for k, e in pred.items() if e.title},
        {(k, norm(r.title)) for k, r in t_keys.items()},
    )
    board.score(
        layout,
        "experience.company",
        {(k, norm(e.company.value)): e.company.confidence for k, e in pred.items() if e.company},
        {(k, norm(r.company)) for k, r in t_keys.items()},
    )
    board.score(
        layout,
        "experience.dates",
        {
            (
                k,
                e.dates.value.end,
                e.dates.value.current,
                e.dates.value.precision,
            ): e.dates.confidence
            for k, e in pred.items()
            if e.dates
        },
        {(k, *expected_dates(r)[1:]) for k, r in t_keys.items()},
    )
    board.score(
        layout,
        "experience.location",
        {(k, norm(e.location.value)): e.location.confidence for k, e in pred.items() if e.location},
        {(k, norm(r.location)) for k, r in t_keys.items() if r.location},
    )
    board.score(
        layout,
        "experience.bullets",
        {(k, norm(b.value)): b.confidence for k, e in pred.items() for b in e.bullets},
        {(k, norm(b)) for k, r in t_keys.items() for b in r.bullets},
    )


def _score_education(board: Scoreboard, layout: str, truth: Truth, resume: Resume) -> None:
    t = {norm(e.institution): e for e in truth.education}
    pred = {
        (norm(e.institution.value) if e.institution else f"?{i}"): e for i, e in enumerate(resume.education)
    }
    board.score(
        layout,
        "education.institution",
        {k: e.institution.confidence for k, e in pred.items() if e.institution},
        set(t),
    )
    board.score(
        layout,
        "education.degree",
        {(k, norm(e.degree.value)): e.degree.confidence for k, e in pred.items() if e.degree},
        {(k, norm(x.degree)) for k, x in t.items()},
    )
    board.score(
        layout,
        "education.field_of_study",
        {
            (k, norm(e.field_of_study.value)): e.field_of_study.confidence
            for k, e in pred.items()
            if e.field_of_study
        },
        {(k, norm(x.field_of_study)) for k, x in t.items() if x.field_of_study},
    )
    board.score(
        layout,
        "education.dates",
        {(k, e.dates.value.start, e.dates.value.end): e.dates.confidence for k, e in pred.items() if e.dates},
        {(k, *expected_edu_dates(x)) for k, x in t.items()},
    )
    board.score(
        layout,
        "education.gpa",
        {(k, e.gpa.value): e.gpa.confidence for k, e in pred.items() if e.gpa},
        {(k, x.gpa) for k, x in t.items() if x.gpa},
    )


def _score_loss(board: Scoreboard, truth: Truth, resume: Resume) -> None:
    blob = norm("\n".join(_texts(resume)))
    strings = [truth.name, truth.summary, truth.location, truth.email]
    for role in truth.roles:
        strings += [role.title, role.company, *role.bullets]
    for edu in truth.education:
        strings += [edu.institution, edu.degree]
    strings += [*truth.skills_listed, *truth.skills_unknown]
    strings += [c.name for c in truth.certs] + [p.name for p in truth.projects]
    for text in strings:
        board.total_chars += len(text)
        if norm(text) not in blob:
            board.lost_chars += len(text)
