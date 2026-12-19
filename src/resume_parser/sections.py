"""Section detection from several weak signals.

A line is a heading when enough *independent* signals agree, not because one
regex matched. Wording is the strongest signal ("Experience"), but formatting
(capitals, weight, a larger font, a heading style, space above) both confirms a
doubtful wording ("RELEVANT WORK") and lets a plain-text résumé with no
formatting at all still be read. Scores are integers out of 100 so a threshold is
an exact comparison, and every decision keeps its list of signals for ``--explain``.

Sections never cross a column boundary: each column remembers its own open
section, so a sidebar's last heading cannot swallow the first lines of the main
column, and a continuation page picks up where its column left off.
"""

from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field, replace

from .model import Line
from .schema import SectionInfo
from .vocab import heading_kind

THRESHOLD = 50
_MAX_HEADING_WORDS = 6
_INLINE = re.compile(r"^(?P<label>[A-Za-z][A-Za-z &/]{2,40}?)\s*:\s*(?P<rest>\S.*)$")


@dataclass(slots=True)
class Section:
    kind: str  # header (before any heading) or a vocab kind
    title: str | None
    heading: Line | None
    body: list[Line] = field(default_factory=list)
    column: str = ""
    info: SectionInfo | None = None


@dataclass(frozen=True, slots=True)
class _Context:
    body_size: float | None
    typical_gap: float


def _context(lines: list[Line]) -> _Context:
    sizes = [ln.size for ln in lines if ln.size]
    gaps = [ln.gap_before for ln in lines if ln.gap_before > 0]
    return _Context(
        statistics.median(sizes) if sizes else None,
        statistics.median(gaps) if gaps else 0.0,
    )


def score_heading(line: Line, ctx: _Context, text: str | None = None) -> tuple[int, list[str], str | None]:
    """Score ``line`` as a heading: ``(score, signals, kind)``; ``kind`` may be ``None``."""
    label = (text if text is not None else line.text).strip().rstrip(":").strip()
    words = label.split()
    if (
        line.bullet
        or not words
        or len(words) > _MAX_HEADING_WORDS
        or len(label) > 60
        or "@" in label
        or sum(ch.isdigit() for ch in label) >= 3
        or (len(words) > 2 and label.endswith("."))
    ):
        return 0, [], None
    signals: list[str] = []
    score = 0
    found = heading_kind(label) if len(words) <= 4 else None
    kind = found[0] if found else None
    if found:
        strong = found[1] == "exact"
        score += 60 if strong else 25
        signals.append(f"wording:{found[1]}")
    letters = [c for c in label if c.isalpha()]
    if len(letters) >= 3 and all(c.isupper() for c in letters):
        score += 12
        signals.append("caps")
    if line.bold:
        score += 12
        signals.append("bold")
    if line.size and ctx.body_size and line.size >= 1.1 * ctx.body_size:
        score += 12
        signals.append("size")
    if line.heading_style:
        score += 40
        signals.append("style:heading")
    if line.gap_before > 0 and line.gap_before >= 1.5 * ctx.typical_gap:
        score += 8
        signals.append("spacing")
    if len(words) <= 4 and not label.endswith((".", ",", ";")):
        score += 6
        signals.append("short")
    return score, signals, kind


def _inline_heading(line: Line, ctx: _Context) -> tuple[int, list[str], str, str] | None:
    """``Skills: Python, Go`` on one line: a heading plus its first content."""
    match = _INLINE.match(line.text)
    if not match:
        return None
    label = match.group("label")
    found = heading_kind(label)
    if not found or found[1] != "exact" or found[0] == "other" or len(label.split()) > 4:
        return None
    score, signals, kind = score_heading(line, ctx, label)
    if kind is None or score < THRESHOLD:
        return None
    return score, signals, kind, match.group("rest").strip()


def split_sections(lines: list[Line]) -> list[Section]:
    ctx = _context(lines)
    sections: list[Section] = []
    open_by_column: dict[str, Section] = {}
    last_titled: Section | None = None
    first_in_column: set[str] = set()
    last_page = lines[0].page if lines else 1

    for line in lines:
        column = line.column
        is_first = column not in first_in_column
        first_in_column.add(column)
        score, signals, kind = score_heading(line, ctx)
        inline = _inline_heading(line, ctx) if kind is None or score < THRESHOLD else None
        current = open_by_column.get(column)

        # A heading with no wording behind it is only believed away from the
        # top of a column, where a styled name would otherwise pass for one.
        if kind is None and is_first:
            score = 0
        if score >= THRESHOLD:
            section = Section(
                kind=kind or "other",
                title=line.text.strip().rstrip(":"),
                heading=line,
                column=column,
                info=SectionInfo(
                    kind=kind or "other",
                    title=line.text.strip().rstrip(":"),
                    page=line.page,
                    line=line.number,
                    score=round(score / 100, 2),
                    signals=tuple(signals),
                ),
            )
            sections.append(section)
            open_by_column[column] = section
            last_titled = section
        elif inline is not None and not (current and current.kind == inline[2]):
            iscore, isignals, ikind, rest = inline
            label = line.text.split(":", 1)[0].strip()
            section = Section(
                kind=ikind,
                title=label,
                heading=line,
                column=column,
                info=SectionInfo(
                    ikind,
                    label,
                    line.page,
                    line.number,
                    round(iscore / 100, 2),
                    (*isignals, "inline"),
                ),
            )
            section.body.append(replace(line, text=rest, bullet=False))
            sections.append(section)
            open_by_column[column] = section
            last_titled = section
        else:
            if current is None:
                new_page = line.page != last_page
                # A table that starts right under a heading is that heading's content
                # (a layout table holding the whole body), not a new headerless region.
                under_heading = (
                    column.startswith("t")
                    and last_titled is not None
                    and last_titled.column == ""
                    and sections[-1] is last_titled
                )
                if last_titled is not None and ((new_page and column == "") or under_heading):
                    current = last_titled
                else:
                    current = Section(kind="header", title=None, heading=None, column=column)
                    sections.append(current)
                open_by_column[column] = current
            current.body.append(line)
        last_page = line.page
    return sections
