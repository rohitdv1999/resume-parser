"""The conservation check: every source line is accounted for.

Parsers lose content quietly. A skills line that did not match, a job whose
title was withheld, a heading the section detector did not know: each leaves
text in the file that appears nowhere in the output, and nothing says so. This
module closes that gap. Every physical line ends up in exactly one of three
places:

* assigned: some field cites it as evidence (or it is a recognised heading);
* removed: page furniture, kept with its reason;
* unassigned: seen, not used. This list is the parser's own bug report.
"""

from __future__ import annotations

import bisect
import dataclasses
from collections.abc import Iterator, Sequence
from typing import Any

from .model import Document, Line
from .schema import Conservation, Evidence, LineRecord, Withheld
from .sections import Section


def iter_evidence(obj: Any) -> Iterator[Evidence]:
    """Every :class:`Evidence` reachable from ``obj``, depth first."""
    if isinstance(obj, Evidence):
        yield obj
    elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        for f in dataclasses.fields(obj):
            if f.name != "conservation":
                yield from iter_evidence(getattr(obj, f.name))
    elif isinstance(obj, tuple | list):
        for item in obj:
            yield from iter_evidence(item)


def _alnum(text: str) -> int:
    return sum(ch.isalnum() for ch in text)


def check(
    document: Document,
    sections: Sequence[Section],
    resume_fields: Any,
    withheld: Sequence[Withheld],
) -> Conservation:
    keys = [ln.key for ln in document.lines]
    assigned: set[tuple[int, int]] = set()

    def cover(first: tuple[int, int], last: tuple[int, int]) -> set[tuple[int, int]]:
        lo = bisect.bisect_left(keys, first)
        hi = bisect.bisect_right(keys, last)
        return {k for k in keys[lo:hi] if k not in document.removed}

    for evidence in iter_evidence(resume_fields):
        assigned |= cover((evidence.page, evidence.line), (evidence.end_page, evidence.end_line))
    for section in sections:
        if section.heading is not None:
            assigned |= cover(section.heading.key, section.heading.last)

    section_of: dict[tuple[int, int], Section] = {}
    for section in sections:
        for line in ([section.heading] if section.heading else []) + section.body:
            for key in cover(line.key, line.last):
                section_of.setdefault(key, section)

    withheld_keys: set[tuple[int, int]] = set()
    for item in withheld:
        withheld_keys |= cover(
            (item.evidence.page, item.evidence.line),
            (item.evidence.end_page, item.evidence.end_line),
        )

    by_key: dict[tuple[int, int], Line] = {ln.key: ln for ln in document.lines}
    unassigned: list[LineRecord] = []
    for key in keys:
        if key in assigned or key in document.removed:
            continue
        owner = section_of.get(key)
        if key in withheld_keys:
            reason = "withheld_low_confidence"
        elif owner is not None and owner.kind == "other":
            reason = "unparsed_section"
        else:
            reason = "no_field_matched"
        unassigned.append(
            LineRecord(
                key[0],
                key[1],
                by_key[key].raw,
                reason,
                owner.title or owner.kind if owner else None,
            )
        )

    removed = tuple(
        LineRecord(k[0], k[1], by_key[k].raw, reason)
        for k, reason in sorted(document.removed.items())
        if k in by_key
    )
    live = [by_key[k] for k in keys if k not in document.removed]
    total_chars = sum(_alnum(ln.raw) for ln in live)
    lost_chars = sum(_alnum(r.text) for r in unassigned)
    return Conservation(
        total_lines=len(keys),
        assigned_lines=len(assigned),
        removed=removed,
        unassigned=tuple(unassigned),
        unassigned_char_ratio=round(lost_chars / total_chars, 4) if total_chars else 0.0,
    )
