"""Total experience, gaps and overlaps, with overlapping roles counted once."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from .dates import month_label
from .experience import Role
from .schema import ExperienceSummary, Field, Gap, Overlap

#: A stretch with no role shorter than this is a handover, not a gap.
GAP_MIN_MONTHS = 3
#: Roles sharing fewer months than this are a normal handover, not an overlap.
OVERLAP_MIN_MONTHS = 2


def resolve_as_of(roles: Sequence[Role], argument: date | None) -> tuple[int | None, str]:
    """The month "Present" means: the caller's date, else the latest date in the file."""
    if argument is not None:
        return argument.year * 12 + argument.month - 1, "argument"
    latest: int | None = None
    for role in roles:
        hit = role.hit
        if hit is None:
            continue
        candidate = hit.first.start_month() if hit.current else None
        if candidate is None and hit.last is not None:
            span = hit.months(None)
            candidate = span[1] if span else None
        if candidate is not None and (latest is None or candidate > latest):
            latest = candidate
    return latest, ("document" if latest is not None else "none")


def summarise(roles: Sequence[Role], argument: date | None) -> Field[ExperienceSummary] | None:
    as_of, source = resolve_as_of(roles, argument)
    spans: list[tuple[int, int, int]] = []
    excluded: list[int] = []
    approximate = False
    for index, role in enumerate(roles):
        span = role.hit.months(as_of) if role.hit is not None else None
        if span is None:
            excluded.append(index)
            continue
        approximate = approximate or role.hit.approximate  # type: ignore[union-attr]
        spans.append((span[0], span[1], index))
    if not spans:
        return None
    spans.sort()

    total = 0
    gaps: list[Gap] = []
    frontier_end = spans[0][1]
    frontier_role = spans[0][2]
    total += frontier_end - spans[0][0] + 1
    for start, end, index in spans[1:]:
        if start > frontier_end:
            gap = start - frontier_end - 1
            if gap >= GAP_MIN_MONTHS:
                gaps.append(
                    Gap(
                        month_label(frontier_end + 1),
                        month_label(start - 1),
                        gap,
                        frontier_role,
                        index,
                    )
                )
            total += end - start + 1
        elif end > frontier_end:
            total += end - frontier_end
        if end > frontier_end:
            frontier_end, frontier_role = end, index

    overlaps: list[Overlap] = []
    for i, (s1, e1, a) in enumerate(spans):
        for s2, e2, b in spans[i + 1 :]:
            lo, hi = max(s1, s2), min(e1, e2)
            if hi - lo + 1 >= OVERLAP_MIN_MONTHS:
                overlaps.append(Overlap(month_label(lo), month_label(hi), hi - lo + 1, a, b))

    summary = ExperienceSummary(
        total_months=total,
        total_years=round(total / 12, 1),
        approximate=approximate,
        as_of=month_label(as_of) if as_of is not None else None,
        as_of_source=source,
        gaps=tuple(gaps),
        overlaps=tuple(overlaps),
        excluded=tuple(excluded),
    )
    confidence = 0.9
    if approximate:
        confidence -= 0.15
    if excluded:
        confidence -= 0.15
    if source == "document" and any(r.hit and r.hit.current for r in roles):
        confidence -= 0.1
    evidence = tuple(e for _, _, i in spans if (d := roles[i].entry.dates) is not None for e in d.evidence)
    return Field(summary, round(confidence, 2), evidence)


__all__ = ["GAP_MIN_MONTHS", "OVERLAP_MIN_MONTHS", "resolve_as_of", "summarise"]
