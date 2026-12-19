"""Dates and date ranges.

Résumés write time in a dozen ways ("Jan 2020 - Present", "01/2020", "2019-2021",
"Summer 2021", "March – June 2018"), with whichever dash the word processor
produced. This module finds them in a line and says what each one means in whole
months, without ever reading the clock: ``Present`` is resolved by the caller
against an explicit ``as_of`` month, so the same file always gives the same
answer.

Year-only ranges follow one stated convention, because "2019-2021" is honestly
ambiguous (anywhere from 13 to 36 months): the role is taken to last the number
of whole years between the two years, starting in the first month. 2019-2021 is
24 months (Jan 2019 to Dec 2020) and 2021-2023 follows it with no overlap. A
result built from such a range is flagged ``approximate``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}  # fmt: skip
#: First and last month of each season. Winter runs December to February of the
#: following year, so its last month is expressed as 14.
_SEASONS = {
    "spring": (3, 5), "summer": (6, 8), "fall": (9, 11), "autumn": (9, 11), "winter": (12, 14)
}  # fmt: skip

_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_YEAR = r"(?:19[5-9]\d|20\d\d)"
_SEASON = r"(?:spring|summer|fall|autumn|winter)"
_PRESENT = r"(?:present|current(?:ly)?|now|today|ongoing|to\s+date|till\s+date|date)"

_TOKEN = re.compile(
    rf"""(?<![\w$#/.])(?<!\b\d{{3}}-)(?:
        (?P<mon>{_MONTH})\.?[\s,.'’]*(?P<my>{_YEAR})
      | (?P<sea>{_SEASON})\s+(?P<sy>{_YEAR})
      | (?P<nm>0?[1-9]|1[0-2])\s*[/.-]\s*(?P<ny>{_YEAR})
      | (?P<iy>{_YEAR})\s*[/.-]\s*(?P<im>0[1-9]|1[0-2])
      | (?P<yr>{_YEAR})
      | (?P<pres>{_PRESENT})
      | (?P<bare>{_MONTH})\.?
    )(?![\w%]|[.,]\d)""",
    re.I | re.X,
)
_SEPARATOR = re.compile(r"^\s*(?:[-‐‑‒–—―−~]+|(?<!\w)(?:to|until|through|thru|till)(?!\w))\s*$", re.I)


@dataclass(frozen=True, slots=True)
class Point:
    """One date: a month, a season, or only a year."""

    year: int
    month: int | None = None
    season: str | None = None

    def label(self) -> str:
        return f"{self.year}-{self.month:02d}" if self.month else f"{self.year}"

    def start_month(self) -> int:
        """Absolute month index (year * 12 + month - 1) of the earliest month."""
        if self.month:
            return self.year * 12 + self.month - 1
        if self.season:
            return self.year * 12 + _SEASONS[self.season][0] - 1
        return self.year * 12

    def end_month(self) -> int:
        if self.month:
            return self.year * 12 + self.month - 1
        if self.season:
            return self.year * 12 + _SEASONS[self.season][1] - 1
        return self.year * 12 + 11


@dataclass(frozen=True, slots=True)
class DateHit:
    """A date or date range found at ``text[start:end]``."""

    start: int
    end: int
    first: Point
    last: Point | None = None
    current: bool = False

    @property
    def is_range(self) -> bool:
        return self.last is not None or self.current

    @property
    def approximate(self) -> bool:
        """True when the span rests on a year-only endpoint (see module docstring)."""
        points = [p for p in (self.first, self.last) if p is not None]
        return any(p.month is None and p.season is None for p in points)

    @property
    def precision(self) -> str:
        points = [p for p in (self.first, self.last) if p is not None]
        if any(p.season for p in points):
            return "season"
        return "year" if self.approximate else "month"

    def months(self, as_of: int | None) -> tuple[int, int] | None:
        """Inclusive ``(first, last)`` month indices, or ``None`` when unknowable."""
        first = self.first.start_month()
        if self.current:
            last = as_of
        elif self.last is not None:
            if self.last.month is None and self.last.season is None:
                last = first + 12 * max(1, self.last.year - self.first.year) - 1
            else:
                last = self.last.end_month()
        elif self.first.season:
            last = self.first.end_month()
        else:
            return None
        if last is None or last < first:
            return None
        return (first, last)


def _point(match: re.Match[str]) -> Point | None:
    groups = match.groupdict()
    if groups["mon"]:
        month = _MONTHS[groups["mon"][:3].lower()]
        return Point(int(groups["my"]), month)
    if groups["sea"]:
        return Point(int(groups["sy"]), season=groups["sea"].lower())
    if groups["nm"]:
        return Point(int(groups["ny"]), int(groups["nm"]))
    if groups["iy"]:
        return Point(int(groups["iy"]), int(groups["im"]))
    if groups["yr"]:
        return Point(int(groups["yr"]))
    return None


def find_dates(text: str) -> list[DateHit]:
    """Every date or range in ``text``, left to right, ranges merged.

    A bare month before a range's end ("March - June 2018") borrows the year of
    the month it is joined to. A reversed range is dropped rather than repaired:
    a wrong date is worse than a missing one.
    """
    tokens = [(m, _point(m)) for m in _TOKEN.finditer(text)]
    hits: list[DateHit] = []
    i = 0
    while i < len(tokens):
        match, point = tokens[i]
        groups = match.groupdict()
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        joined = nxt is not None and bool(_SEPARATOR.match(text[match.end() : nxt[0].start()]))
        if groups["pres"]:
            i += 1
            continue
        if groups["bare"]:
            if joined and nxt is not None and nxt[1] is not None and nxt[1].month:
                month = _MONTHS[groups["bare"][:3].lower()]
                first = Point(nxt[1].year, month)
                hits.append(DateHit(match.start(), nxt[0].end(), first, nxt[1]))
                i += 2
            else:
                i += 1
            continue
        assert point is not None
        if joined and nxt is not None:
            if nxt[0].groupdict()["pres"]:
                hits.append(DateHit(match.start(), nxt[0].end(), point, current=True))
                i += 2
                continue
            if nxt[1] is not None:
                if nxt[1].start_month() >= point.start_month() or nxt[1].season:
                    hits.append(DateHit(match.start(), nxt[0].end(), point, nxt[1]))
                i += 2
                continue
        hits.append(DateHit(match.start(), match.end(), point))
        i += 1
    return hits


def month_label(index: int) -> str:
    return f"{index // 12}-{index % 12 + 1:02d}"
