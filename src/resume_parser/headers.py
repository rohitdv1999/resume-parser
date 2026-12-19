"""Reading an entry header: which segment is the title, which is the employer.

Experience, education and project headers all share a shape: a few short text
segments, separated by tabs, pipes, dashes or commas, spread over one to three
lines, with a date somewhere. This module splits them and classifies the pieces;
the entity parsers decide what the pieces mean.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .dates import DateHit, find_dates
from .vocab import (
    COMPANY_WORDS,
    INSTITUTION_WORDS,
    LOCATION,
    REMOTE,
    TITLE_WORDS,
)

_SPLIT = re.compile(r"\t+|\s+[|•·]\s+|\s+[–—―‒-]\s+|\s{3,}")
_AT = re.compile(r"\s+(?:at|@)\s+")
_PARENTHETICAL = re.compile(
    r"\(\s*(?:full[- ]time|part[- ]time|contract|contractor|temporary|freelance|internship|seasonal)\s*\)",
    re.I,
)
_SUFFIX_ONLY = frozenset(
    [
        "inc",
        "inc.",
        "llc",
        "ltd",
        "ltd.",
        "corp",
        "corp.",
        "co",
        "co.",
        "plc",
        "gmbh",
        "limited",
        "corporation",
        "company",
    ]
)
_JOINERS = frozenset({"of", "and", "&", "the", "for", "de", "la", "at", "in", "on"})
_WORD = re.compile(r"[A-Za-z][A-Za-z'’+&.-]*")


@dataclass(frozen=True, slots=True)
class Segment:
    text: str
    line: int  # index of the header line it came from
    kind: str  # title | company | institution | location | unknown


def words(text: str) -> list[str]:
    return [w.lower().strip(".'’-") for w in _WORD.findall(text)]


def has_title_word(text: str) -> bool:
    return any(w in TITLE_WORDS for w in words(text))


def has_institution_word(text: str) -> bool:
    return any(w in INSTITUTION_WORDS for w in words(text))


def looks_like_name(text: str) -> bool:
    """Shaped like a proper name: short, and every content word capitalised."""
    tokens = text.split()
    if not 1 <= len(tokens) <= 6:
        return False
    for token in tokens:
        if token.lower() in _JOINERS or not token[0].isalpha():
            continue
        if not token[0].isupper():
            return False
    return True


def title_strength(text: str) -> float:
    """0.0 when no title vocabulary; higher when the *last* word is a role noun."""
    ws = words(text)
    hits = [w for w in ws if w in TITLE_WORDS]
    if not hits:
        return 0.0
    return 1.0 if ws[-1] in TITLE_WORDS or ws[-1].rstrip("s") in TITLE_WORDS else 0.8


def classify(text: str) -> str:
    """title | company | institution | unknown, decided by vocabulary only."""
    ws = words(text)
    if not ws:
        return "unknown"
    if has_institution_word(text):
        return "institution"
    title = any(w in TITLE_WORDS for w in ws)
    company = any(w in COMPANY_WORDS for w in ws)
    if title and company:
        return "title" if ws[-1] in TITLE_WORDS or ws[-1].rstrip("s") in TITLE_WORDS else "company"
    if title:
        return "title"
    if company:
        return "company"
    return "unknown"


def strip_dates(text: str) -> tuple[str, list[DateHit]]:
    """Remove date text from a line, leaving a tab where it was."""
    hits = find_dates(text)
    residual = text
    for hit in sorted(hits, key=lambda h: h.start, reverse=True):
        residual = residual[: hit.start] + "\t" + residual[hit.end :]
    residual = re.sub(r"\(\s*\)|\[\s*\]", "\t", residual)
    return residual, hits


def split_header_line(text: str, index: int) -> tuple[list[Segment], list[str]]:
    """Split one date-free header line into segments and any locations found."""
    text = _PARENTHETICAL.sub("\t", text)
    locations: list[str] = []
    for found in LOCATION.finditer(text):
        locations.append(re.sub(r"\s+\d{5}(?:-\d{4})?$", "", found.group("place")))
    text = LOCATION.sub("\t", text)
    for remote in REMOTE.finditer(text):
        locations.append(remote.group().strip())
    text = REMOTE.sub("\t", text)

    segments: list[Segment] = []
    for part in _SPLIT.split(text):
        part = part.strip(" ,;:()[]")
        if not part:
            continue
        pieces = _AT.split(part, maxsplit=1)
        if len(pieces) == 2 and has_title_word(pieces[0]):
            candidates = pieces
        elif part.count(", ") == 1:
            left, right = part.split(", ")
            splittable = (
                len(right.split()) <= 6
                and right.lower().strip(".") not in _SUFFIX_ONLY
                and (
                    has_title_word(left)
                    or has_title_word(right)
                    or has_institution_word(left)
                    or has_institution_word(right)
                )
            )
            candidates = [left, right] if splittable else [part]
        else:
            candidates = [part]
        for candidate in candidates:
            candidate = candidate.strip(" ,;:")
            if candidate:
                segments.append(Segment(candidate, index, classify(candidate)))
    return segments, locations
