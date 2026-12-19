"""Page furniture: headers, footers, page numbers and rules.

Furniture is not résumé content, and leaving it in poisons parsing in a specific
way: a running header ("Jane Doe | Resume") lands in the middle of the experience
section on page two and gets read as a job. Dropped lines are never discarded
silently; each one is kept with its reason so the conservation report can list
it.

Repeats are detected by text shape (digits masked, so "Page 2" matches
"Page 3") and by position (the same strip of the page on more than one page).
A repeated *header* keeps its first occurrence, because on page one the same
strip is where the name and contact line live. A repeated *footer* has no such
first occurrence worth keeping.
"""

from __future__ import annotations

import re

from ..model import Document, Line, SourceKind

_ZONE = 0.10
_POSITION_TOLERANCE = 12.0
_PAGE_NUMBER = re.compile(r"^(?:page\s*)?\d{1,3}(?:\s*(?:of|/)\s*\d{1,3})?$|^[-–—]\s*\d{1,3}\s*[-–—]$", re.I)
_PAGE_WORD = re.compile(r"^page\s+\d{1,3}(?:\s+of\s+\d{1,3})?$", re.I)
#: "Jane Doe | Page 1": a name plus a page counter, which a lone page cannot reveal by repetition.
_PAGE_TAIL = re.compile(r"[|·•–—-]\s*page\s+\d{1,3}(?:\s+of\s+\d{1,3})?$", re.I)


def _shape(line: Line) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\d+", "#", line.text.lower())).strip()


def _has_content(line: Line) -> bool:
    return any(ch.isalnum() for ch in line.text)


def find_furniture(document: Document) -> dict[tuple[int, int], str]:
    """Map ``(page, number)`` to the reason a physical line is furniture."""
    reasons: dict[tuple[int, int], str] = {}
    pdf = document.kind is SourceKind.PDF
    heights = {p.number: p.height for p in document.pages}

    zones: dict[tuple[str, str], list[Line]] = {}
    for line in document.lines:
        height = heights.get(line.page, 0.0)
        if pdf and height:
            in_top = line.bottom < _ZONE * height
            in_bottom = line.top > (1 - _ZONE) * height
            if (in_top or in_bottom) and (_PAGE_NUMBER.match(line.text) or _PAGE_TAIL.search(line.text)):
                reasons[line.key] = "page_number"
                continue
            if in_top or in_bottom:
                zones.setdefault(("top" if in_top else "bottom", _shape(line)), []).append(line)
        if _PAGE_WORD.match(line.text):
            reasons[line.key] = "page_number"

    for (where, _), group in zones.items():
        pages = {ln.page for ln in group}
        if len(pages) < 2:
            continue
        anchor = group[0].top
        if any(abs(ln.top - anchor) > _POSITION_TOLERANCE for ln in group):
            continue
        first = min(pages)
        for ln in group:
            if where == "bottom" or first != 1 or ln.page != first:
                reasons.setdefault(ln.key, f"repeated_{where}")
    return reasons


def is_decoration(line: Line) -> bool:
    """A line with nothing readable on it: rules, separators, stray markers."""
    return not _has_content(line)
