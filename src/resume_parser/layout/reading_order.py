"""Reading order for PDF pages: words in, ordered lines out.

A PDF stores glyphs in whatever order the producer drew them. For a two-column
résumé that order is rarely the order a person reads, and a content-stream dump
interleaves the columns line by line ("Skills" next to "Experience"). The order
is rebuilt here from geometry:

1. Find a *gutter*: a stretch of the x axis that almost no row covers. "Almost"
   matters, because a full-width name line or footer crosses every gutter.
2. Rows that cross the gutter are *spanning rows* and are read in place. A
   maximal run of consecutive rows that do not cross it is a column group, and
   is read left column first, then right. A column that outlasts the other (a
   long main column beside a short sidebar) stays one run, tail included.
3. A gutter only counts when both sides are dense and regular enough to be real
   columns. Two sides that pair up row for row, or a right side with one row per
   job, are a table (a title on the left, a right-aligned date on every row) and
   stay one line with a tab in it, because the experience parser reads
   "Title<TAB>Jan 2020 - Present" directly.

Each line records the path of the column it came from; sections never run across
a column boundary, which is what stops a sidebar's last section from swallowing
the first lines of the main column.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, replace
from itertools import pairwise

from ..model import Line, Word
from .glyphs import normalize_text, split_marker

_MAX_DEPTH = 8
_MIN_COLUMN_ROWS = 3
_MIN_COLUMN_SHARE = 0.15
#: A horizontal gap wider than this many font sizes is written as a tab.
_TAB_GAP_EM = 2.2
#: Shares of rows that may cross a gutter (a header, a footer), tightest first. Trying
#: the strictest first keeps the gutter tight; a ragged sidebar edge would widen a loose one.
_SPANNING_SHARES = (0.0, 0.04, 0.08, 0.15, 0.25)


@dataclass(slots=True)
class _Row:
    words: list[Word]
    top: float
    bottom: float


def _rows(words: list[Word]) -> list[_Row]:
    """Cluster words into visual rows by vertical overlap."""
    rows: list[_Row] = []
    for word in sorted(words, key=lambda w: ((w.top + w.bottom) / 2, w.x0)):
        centre = (word.top + word.bottom) / 2
        if rows and rows[-1].top - 1.0 <= centre <= rows[-1].bottom + 1.0:
            row = rows[-1]
            row.words.append(word)
            row.top = min(row.top, word.top)
            row.bottom = max(row.bottom, word.bottom)
        else:
            rows.append(_Row([word], word.top, word.bottom))
    return rows


def _merge_spans(words: list[Word]) -> list[tuple[float, float]]:
    merged: list[tuple[float, float]] = []
    for lo, hi in sorted((w.x0, w.x1) for w in words):
        if merged and lo <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    return merged


def _pitch(rows: list[_Row]) -> float:
    centres = [(r.top + r.bottom) / 2 for r in rows]
    steps = sorted(b - a for a, b in pairwise(centres) if b - a > 0.5)
    return steps[len(steps) // 2] if steps else 1.0


def _regular(words: list[Word], pitch: float) -> bool:
    """Do the rows of a candidate column sit one after another down the page?

    A column of text is dense: its rows follow each other at the line pitch (a
    section gap now and then). A run of right-aligned dates is sparse: one row
    per job, with the whole body of the job between them. Telling these apart
    is what keeps ``Title ........ dates`` rows from being read as two columns.
    """
    centres = [(r.top + r.bottom) / 2 for r in _rows(words)]
    gaps = [b - a for a, b in pairwise(centres)]
    return bool(gaps) and sum(1 for g in gaps if g <= 2.2 * pitch) >= 0.6 * len(gaps)


def _tabular(left: list[Word], right: list[Word]) -> bool:
    """True when the two sides are one table row-for-row, not two columns."""
    left_rows, right_rows = _rows(left), _rows(right)
    if abs(len(left_rows) - len(right_rows)) > 1:
        return False
    aligned = sum(
        1
        for r in right_rows
        if any(abs((r.top + r.bottom) / 2 - (lr.top + lr.bottom) / 2) < 3.0 for lr in left_rows)
    )
    if aligned < 0.9 * len(right_rows):
        return False

    def extent(ws: list[Word]) -> float:
        return max(w.x1 for w in ws) - min(w.x0 for w in ws)

    narrow_rows = right_rows if extent(right) <= extent(left) else left_rows
    return max(len(r.words) for r in narrow_rows) <= 4


def _coverage_gutter(rows: list[_Row], min_width: float, share: float) -> tuple[float, float] | None:
    """The widest interior x-interval that at most ``share`` of the rows cover."""
    words = [w for r in rows for w in r.words]
    lo, hi = min(w.x0 for w in words), max(w.x1 for w in words)
    cover = [0] * (math.ceil(hi - lo) + 2)
    for row in rows:
        for a, b in _merge_spans(row.words):
            for x in range(int(a - lo), int(b - lo) + 1):
                cover[x] += 1
    limit = share * len(rows)
    best: tuple[float, float] | None = None
    x = 0
    while x < len(cover):
        if cover[x] > limit:
            x += 1
            continue
        start = x
        while x < len(cover) and cover[x] <= limit:
            x += 1
        interior = start > 0 and x < len(cover) and x - start >= min_width
        if interior and (best is None or (x - start) > (best[1] - best[0])):
            best = (lo + start, lo + x)
    return best


def _crosses(row: _Row, gutter: tuple[float, float]) -> bool:
    return any(w.x0 < gutter[1] and w.x1 > gutter[0] for w in row.words)


def _column_run(run: list[_Row], gutter: tuple[float, float], pitch: float) -> bool:
    left = [w for r in run for w in r.words if w.x1 <= gutter[0] + 0.01]
    right = [w for r in run for w in r.words if w.x0 >= gutter[1] - 0.01]
    if not left or not right:
        return False
    need = max(_MIN_COLUMN_ROWS, math.ceil(_MIN_COLUMN_SHARE * len(run)))
    if len(_rows(left)) < need or len(_rows(right)) < need:
        return False
    return not _tabular(left, right) and _regular(left, pitch) and _regular(right, pitch)


def _split_at(
    rows: list[_Row], gutter: tuple[float, float], path: str, min_width: float, depth: int
) -> list[tuple[str, list[Word]]] | None:
    """Read ``rows`` as columns around ``gutter``; ``None`` if no run is a real column pair."""
    pitch = _pitch(rows)
    blocks: list[tuple[str, list[Word]]] = []
    plain: list[Word] = []
    found = False
    index = 0
    while index < len(rows):
        if _crosses(rows[index], gutter):
            plain += rows[index].words
            index += 1
            continue
        end = index
        while end < len(rows) and not _crosses(rows[end], gutter):
            end += 1
        run = rows[index:end]
        flat = [w for r in run for w in r.words]
        if _column_run(run, gutter, pitch):
            found = True
            if plain:
                blocks.append((path, plain))
                plain = []
            blocks += _cut([w for w in flat if w.x1 <= gutter[0] + 0.01], path + "L", min_width, depth + 1)
            blocks += _cut([w for w in flat if w.x0 >= gutter[1] - 0.01], path + "R", min_width, depth + 1)
        else:
            plain += flat
        index = end
    if not found:
        return None
    if plain:
        blocks.append((path, plain))
    return blocks


def _cut(words: list[Word], path: str, min_width: float, depth: int) -> list[tuple[str, list[Word]]]:
    """Return ``(column path, words)`` blocks in reading order."""
    if not words or depth >= _MAX_DEPTH:
        return [(path, words)] if words else []
    rows = _rows(words)
    tried: set[tuple[float, float]] = set()
    for share in _SPANNING_SHARES:
        gutter = _coverage_gutter(rows, min_width, share)
        if gutter is None or gutter in tried:
            continue
        tried.add(gutter)
        blocks = _split_at(rows, gutter, path, min_width, depth)
        if blocks is not None:
            return blocks
    return [(path, words)]


def _dominant_size(words: list[Word]) -> float:
    weight: dict[float, int] = {}
    for w in words:
        key = round(w.size, 1)
        weight[key] = weight.get(key, 0) + len(w.text)
    return max(weight.items(), key=lambda kv: (kv[1], kv[0]))[0]


def _row_line(row: _Row, page: int, column: str) -> Line:
    words = sorted(row.words, key=lambda w: w.x0)
    size = _dominant_size(words)
    pieces = [words[0].text]
    for prev, word in pairwise(words):
        gap = word.x0 - prev.x1
        pieces.append(("\t" if gap > _TAB_GAP_EM * size else " ") + word.text)
    raw = "".join(pieces)
    bullet, rest = split_marker(raw, symbolic_first=words[0].symbolic)
    marker_words = 1 if bullet and len(words) > 1 and rest != raw else 0
    first_text = words[marker_words] if marker_words < len(words) else words[0]
    letters = [(len(w.text), w.bold) for w in words]
    bold_chars = sum(n for n, b in letters if b)
    return Line(
        page=page,
        number=0,
        raw=raw.strip(),
        text=normalize_text(rest),
        bullet=bullet,
        x0=first_text.x0,
        x1=max(w.x1 for w in words),
        top=row.top,
        bottom=row.bottom,
        size=size,
        bold=bold_chars >= 0.8 * sum(n for n, _ in letters),
        column=column,
    )


def page_lines(words: list[Word], page: int) -> list[Line]:
    """Ordered lines for one page, numbered from 1 with ``gap_before`` filled in."""
    if not words:
        return []
    min_width = max(12.0, 1.1 * statistics.median(w.size for w in words))
    lines = [
        _row_line(row, page, path) for path, block in _cut(words, "", min_width, 0) for row in _rows(block)
    ]
    out: list[Line] = []
    for i, line in enumerate(lines, start=1):
        before = lines[i - 2] if i > 1 else None
        gap = max(0.0, line.top - before.bottom) if before and before.column == line.column else 0.0
        out.append(replace(line, number=i, gap_before=round(gap, 2)))
    return out
