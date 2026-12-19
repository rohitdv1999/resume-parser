"""Joining the physical lines of one bullet.

A bullet that wraps is one statement spread over several lines, and the parser
must see it as one: a "bullet" that stops mid-sentence is wrong data, and so is
a continuation read as a job title. The decision uses three signals, any of
which alone would misfire:

* geometry: a hanging indent (the continuation starts at or right of the bullet
  text) and a tight vertical gap;
* style: same weight and size, so a bold company line is never absorbed;
* sentence shape: when there is no indent to go on (flush-left text files), a
  lowercase start after an unfinished sentence still counts.
"""

from __future__ import annotations

from dataclasses import replace

from ..model import Line, SourceKind
from .glyphs import join_wrapped

_INDENT_TOLERANCE = 1.5
_SENTENCE_END = (".", "!", "?", ":", ";")
#: Share of the next word's estimated width that must not fit, to call a break a wrap.
_WORD_FIT = 0.8


def _tight(previous: Line, line: Line, kind: SourceKind) -> bool:
    if kind is SourceKind.TEXT:
        return line.gap_before == 0.0
    height = max(line.bottom - line.top, 1.0)
    return line.gap_before <= 0.75 * height


def _same_style(previous: Line, line: Line) -> bool:
    if previous.bold != line.bold:
        return False
    if previous.size is not None and line.size is not None:
        return abs(previous.size - line.size) <= 0.6
    return True


def _filled(previous: Line, line: Line, edge: float) -> bool:
    """Would the first word of ``line`` have fitted at the end of ``previous``?

    If it would, the break was the author's, not the wrap's. Widths are
    estimated from the line's own average character width, so this works for a
    proportional font and for a text file's character columns alike.
    """
    first = line.text.split(None, 1)[0] if line.text.strip() else ""
    average = (previous.x1 - previous.x0) / max(len(previous.text), 1)
    return previous.x1 + _WORD_FIT * (len(first) + 1) * average >= edge


_SMALL_WORDS = frozenset({"and", "of", "the", "for", "at", "in", "a", "an", "to", "&", "|", "-", "–"})


def _title_cased(text: str) -> bool:
    """``Senior Software Engineer``: a header shape, not the tail of a sentence."""
    words = [w for w in text.replace("\t", " ").split() if w.lower() not in _SMALL_WORDS]
    return len(words) >= 2 and all(w[:1].isupper() or not w[:1].isalpha() for w in words)


def _continues(previous: Line, line: Line, kind: SourceKind, edge: float) -> bool:
    if not previous.bullet or line.bullet or line.heading_style:
        return False
    if previous.column != line.column or not any(ch.isalnum() for ch in line.text):
        return False
    if not _tight(previous, line, kind) or not _same_style(previous, line):
        return False
    hanging = line.x0 >= previous.x0 - _INDENT_TOLERANCE
    lowercase = not line.text[:1].isupper()
    # A header can sit exactly under the hanging indent. What tells it from a
    # wrapped line is that a wrapped line follows a line that ran to the margin.
    filled = _filled(previous, line, edge)
    unfinished = line.text[:1].islower() and not previous.text.rstrip().endswith(_SENTENCE_END)
    # In a laid-out page a line that sits exactly under the bullet text is a wrap. In a
    # text file the same indent is how a header under a bullet list looks, so it needs
    # the stronger evidence above.
    aligned = kind is not SourceKind.TEXT and abs(line.x0 - previous.x0) <= _INDENT_TOLERANCE
    if kind is SourceKind.TEXT and _title_cased(line.text) and not filled:
        return unfinished
    return (hanging and (lowercase or filled)) or aligned or unfinished


def merge_wrapped(lines: list[Line], kind: SourceKind) -> list[Line]:
    """Return logical lines: wrapped bullets merged, everything else untouched."""
    edges: dict[tuple[int, str], float] = {}
    for line in lines:
        if line.bullet:
            key = (line.page, line.column)
            edges[key] = max(edges.get(key, 0.0), line.x1)
    merged: list[Line] = []
    for line in lines:
        if merged and _continues(merged[-1], line, kind, edges.get((line.page, line.column), 0.0)):
            head = merged[-1]
            end_page, end_number = line.last
            merged[-1] = replace(
                head,
                raw=f"{head.raw}\n{line.raw}",
                text=join_wrapped(head.text, line.text),
                x1=line.x1,  # the last physical line decides whether the next one wraps
                bottom=line.bottom,
                end_page=end_page,
                end_number=end_number,
            )
        else:
            merged.append(line)
    return merged
