"""Experience entries.

The section is read as a stream of *blocks*: runs of short header-like lines,
separated by body lines (bullets and prose). A block is the header of one role,
or of several (a company with two titles under it). Dates anchor a role; the
lines around the date supply the title, the employer and the place, in whichever
order the résumé writes them.

Order is never assumed. Vocabulary decides first (a segment with "Engineer" in it
is a title). Where vocabulary is silent, the order the *other* roles in the same
résumé use is the prior, and with neither the fields are left blank rather than
guessed. A role with a title and dates but no employer inherits the previous
role's employer, which is how a promotion is written.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from .dates import DateHit, find_dates
from .headers import (
    Segment,
    looks_like_name,
    split_header_line,
    strip_dates,
    title_strength,
)
from .layout.glyphs import join_wrapped
from .model import Line
from .policy import Policy
from .schema import DateRange, Evidence, Experience, Field, evidence_of, make_field

_PROSE_WORDS = 12
_LABEL_LINE = re.compile(
    r"^(?:technologies|technology|tech stack|tools|environment|stack|skills used)\b[^:]{0,20}:",
    re.I,
)
_MAX_LEADING = 3
_MAX_TRAILING = 2


def is_prose(line: Line, hits: Sequence[DateHit]) -> bool:
    text = line.text
    if _LABEL_LINE.match(text):
        return True
    if any(h.is_range for h in hits):
        return False
    words = text.split()
    return len(words) >= _PROSE_WORDS or (len(words) > 4 and text.endswith(".")) or text[:1].islower()


def is_anchor(line: Line, hits: Sequence[DateHit]) -> bool:
    if not hits:
        return False
    if any(h.is_range or h.first.season for h in hits):
        return True
    return len(line.text.split()) <= 10 and not line.text.endswith(".")


def date_range_of(hit: DateHit) -> DateRange:
    if hit.current:
        return DateRange(hit.first.label(), None, True, hit.precision)
    if hit.last is not None:
        return DateRange(hit.first.label(), hit.last.label(), False, hit.precision)
    if hit.first.season:
        from .dates import month_label

        span = hit.months(None)
        assert span is not None
        return DateRange(month_label(span[0]), month_label(span[1]), False, "season")
    return DateRange(hit.first.label(), None, False, hit.precision)


def evidence_runs(lines: Sequence[Line]) -> tuple[Evidence, ...]:
    """One :class:`Evidence` per contiguous run of lines."""
    runs: list[list[Line]] = []
    for line in lines:
        if runs and runs[-1][-1].last[0] == line.page and runs[-1][-1].last[1] + 1 >= line.number:
            runs[-1].append(line)
        else:
            runs.append([line])
    return tuple(evidence_of(run) for run in runs)


@dataclass(slots=True)
class _Header:
    lines: list[tuple[Line, list[DateHit]]]
    anchor: int | None  # index into lines, or None
    bullets: list[Line] = field(default_factory=list)
    prose: list[Line] = field(default_factory=list)


@dataclass(slots=True)
class Role:
    """A parsed experience entry together with its date hit (for the timeline)."""

    entry: Experience
    hit: DateHit | None


@dataclass(slots=True)
class _Draft:
    title: Segment | None = None
    company: Segment | None = None
    location: str | None = None
    location_line: Line | None = None
    hit: DateHit | None = None
    date_line: Line | None = None
    title_conf: float = 0.0
    company_conf: float = 0.0
    order: str | None = None  # title_first | company_first
    lines: list[Line] = field(default_factory=list)
    bullets: list[Line] = field(default_factory=list)
    prose: list[Line] = field(default_factory=list)


def _blocks(lines: Sequence[Line]) -> list[_Header]:
    """Group a section into header blocks, each followed by its body lines."""

    blocks: list[_Header] = []
    current: _Header | None = None
    orphans: list[Line] = []
    for line in lines:
        hits = find_dates(line.text)
        if line.bullet:
            body_kind = "bullet"
        elif is_prose(line, hits):
            body_kind = "prose"
        else:
            body_kind = "header"
        if body_kind == "header":
            if current is None or current.bullets or current.prose:
                current = _Header([], None)
                blocks.append(current)
            current.lines.append((line, hits))
            if current.anchor is None and is_anchor(line, hits):
                current.anchor = len(current.lines) - 1
        elif current is not None:
            (current.bullets if body_kind == "bullet" else current.prose).append(line)
        else:
            orphans.append(line)
    return blocks


def _resolve(header_lines: list[tuple[Line, list[DateHit]]], anchor: int | None) -> _Draft:
    draft = _Draft(lines=[ln for ln, _ in header_lines])
    segments: list[Segment] = []
    for index, (line, hits) in enumerate(header_lines):
        residual, _ = strip_dates(line.text)
        segs, locations = split_header_line(residual, index)
        segments += segs
        if locations and draft.location is None:
            draft.location, draft.location_line = locations[0], line
        if anchor is not None and index == anchor:
            ranged = [h for h in hits if h.is_range or h.first.season]
            draft.hit = (ranged or hits)[0]
            draft.date_line = line
    titles = [s for s in segments if s.kind == "title"]
    companies = [s for s in segments if s.kind in ("company", "institution")]
    unknown = [s for s in segments if s.kind == "unknown" and looks_like_name(s.text)]
    if titles:
        draft.title = titles[0]
        draft.title_conf = 0.9 if title_strength(titles[0].text) == 1.0 else 0.8
    if companies:
        draft.company, draft.company_conf = companies[0], 0.9
    elif unknown and draft.title is not None:
        after = [s for s in unknown if s.line >= draft.title.line]
        draft.company = (after or unknown)[0]
        draft.company_conf = 0.8
    if draft.title and draft.company:
        draft.order = (
            "title_first" if segments.index(draft.title) < segments.index(draft.company) else "company_first"
        )
    elif draft.title is None and draft.company is None and len(unknown) >= 2:
        draft.title, draft.company = unknown[0], unknown[1]  # provisional; the prior decides
        draft.title_conf = draft.company_conf = 0.0
    return draft


def _to_drafts(blocks: list[_Header]) -> list[_Draft]:
    drafts: list[_Draft] = []
    for block in blocks:
        lines = block.lines
        anchors = [i for i, (ln, hits) in enumerate(lines) if is_anchor(ln, hits)]
        if not anchors:
            groups: list[tuple[list[tuple[Line, list[DateHit]]], int | None]] = [
                (lines[-_MAX_LEADING:], None)
            ]
        else:
            groups = []
            start = 0
            for k, a in enumerate(anchors):
                end = a + 1
                if k == len(anchors) - 1:
                    end = min(len(lines), a + 1 + _MAX_TRAILING)
                lo = max(start, a - _MAX_LEADING + 1) if k == 0 else start
                chunk = lines[lo:end]
                groups.append((chunk, a - lo))
                start = a + 1
        for chunk, anchor in groups:
            draft = _resolve(list(chunk), anchor)
            draft.bullets, draft.prose = [], []
            drafts.append(draft)
        drafts[-1].bullets, drafts[-1].prose = block.bullets, block.prose
    return drafts


def parse_experience(lines: Sequence[Line], policy: Policy) -> list[Role]:
    drafts = _to_drafts(_blocks(lines))

    order_votes = [d.order for d in drafts if d.order]
    prior = max(set(order_votes), key=order_votes.count) if order_votes else None
    for draft in drafts:
        if draft.title is not None and draft.title_conf == 0.0:  # provisional pair
            if prior is None:
                draft.title = draft.company = None
            else:
                first, second = draft.title, draft.company
                assert second is not None
                if prior == "company_first":
                    first, second = second, first
                draft.title, draft.company = first, second
                draft.title_conf = draft.company_conf = 0.55

    roles: list[Role] = []
    previous_company: tuple[Segment, Line] | None = None
    previous_location: tuple[str, Line] | None = None
    for draft in drafts:
        line_of = {
            id(s): draft.lines[min(s.line, len(draft.lines) - 1)] for s in (draft.title, draft.company) if s
        }
        title = _segment_field(policy, "experience.title", draft.title, draft.title_conf, line_of, draft)
        company = _segment_field(
            policy, "experience.company", draft.company, draft.company_conf, line_of, draft
        )
        if company is None and draft.title is not None and previous_company is not None and draft.hit:
            seg, src = previous_company
            company = policy.admit(
                "experience.company",
                make_field(seg.text, 0.6, evidence_of([src], seg.text)),
            )
        inherited = draft.company is None and company is not None
        if draft.company is not None and company is not None:
            previous_company = (draft.company, line_of[id(draft.company)])
        dates: Field[DateRange] | None = None
        if draft.hit is not None and draft.date_line is not None:
            lone = not (draft.hit.is_range or draft.hit.first.season)
            dates = policy.admit(
                "experience.dates",
                make_field(
                    date_range_of(draft.hit),
                    0.6 if lone else 0.95,
                    evidence_of([draft.date_line], draft.date_line.text[draft.hit.start : draft.hit.end]),
                ),
            )
        location = None
        if draft.location and draft.location_line is not None:
            location = make_field(draft.location, 0.8, evidence_of([draft.location_line], draft.location))
            previous_location = (draft.location, draft.location_line)
        elif inherited and previous_location is not None:
            # Several roles at one employer print the city once, on the first.
            text, source = previous_location
            location = make_field(text, 0.6, evidence_of([source], text))
        if title is None and company is None and not (dates and draft.bullets):
            if roles and (draft.bullets or draft.prose):
                _merge_body(roles[-1], draft)
            continue
        bullets = tuple(make_field(b.text, 0.95, evidence_of([b])) for b in draft.bullets)
        description = None
        if draft.prose:
            text = ""
            for p in draft.prose:
                text = join_wrapped(text, p.text) if text else p.text
            description = make_field(text, 0.9, *evidence_runs(draft.prose))
        roles.append(
            Role(
                Experience(title, company, location, dates, bullets, description),
                draft.hit if dates else None,
            )
        )
    return roles


def _merge_body(role: Role, draft: _Draft) -> None:
    """A header-less block's body continues the previous role."""
    e = role.entry
    extra = tuple(make_field(b.text, 0.9, evidence_of([b])) for b in draft.bullets)
    role.entry = Experience(e.title, e.company, e.location, e.dates, (*e.bullets, *extra), e.description)


def _segment_field(
    policy: Policy,
    name: str,
    seg: Segment | None,
    confidence: float,
    line_of: dict[int, Line],
    draft: _Draft,
) -> Field[str] | None:
    if seg is None or confidence == 0.0:
        return None
    confidence -= 0.1 if draft.hit is None else 0.0
    return policy.admit(name, make_field(seg.text, confidence, evidence_of([line_of[id(seg)]], seg.text)))
