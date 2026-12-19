"""Contact details: name, emails, phones, links, location.

Contact information is read only from where it can belong to the candidate: the
untitled block at the top of a column and any section called "Contact". An email
address in a "References" section belongs to a referee, and attaching it to the
candidate is the classic false positive, so those sections are never scanned.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from .dates import find_dates
from .model import Line, LinkAnnotation
from .policy import Policy
from .schema import Contact, Field, Link, evidence_of, make_field
from .sections import Section
from .vocab import COMPANY_WORDS, LOCATION, REMOTE, TITLE_WORDS, heading_kind

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
_URL = re.compile(
    r"(?<![\w@])(?:(?:https?://|www\.)[^\s<>()|,;]+"
    r"|(?:[a-z0-9-]+\.)?(?:linkedin\.com/(?:in|company)/|github\.com/|gitlab\.com/|bitbucket\.org/"
    r"|behance\.net/|dribbble\.com/|kaggle\.com/|leetcode\.com/|huggingface\.co/)[^\s<>()|,;]+)",
    re.I,
)
_PHONE = re.compile(r"(?<![\w@/])\+?\(?\d[\d\s().-]{8,18}\d(?:\s*(?:x|ext\.?)\s*\d{1,5})?(?![\w@])")
# letters of any alphabet with accents; whether a token is capitalised is checked separately
_NAME_TOKEN = re.compile(r"^[^\W\d_](?:[^\W\d_]|['’.-])*$")
# letters after a name ("Maria Garcia, MBA") are not part of it
_CREDENTIALS = re.compile(
    r"(?:,\s*(?:MBA|M\.?B\.?A\.?|Ph\.?D\.?|P\.?E\.?|PMP|CPA|CFA|MD|RN|MS|M\.?S\.?|MSc|CISSP))+$"
)
_NOT_NAMES = frozenset({"resume", "résumé", "curriculum vitae", "cv", "curriculum vitæ"})
_TRAILING = ".,;:)]}>"


def _clean_url(url: str) -> str:
    return url.rstrip(_TRAILING)


def link_kind(url: str) -> str:
    host = url.lower()
    if "linkedin.com" in host:
        return "linkedin"
    if "github.com" in host or "gitlab.com" in host or "bitbucket.org" in host:
        return "github"
    return "website"


def in_scope(sections: Sequence[Section]) -> list[Section]:
    return [s for s in sections if s.kind in ("header", "contact")]


def _mask(text: str, spans: list[tuple[int, int]]) -> str:
    chars = list(text)
    for lo, hi in spans:
        chars[lo:hi] = " " * (hi - lo)
    return "".join(chars)


def _is_phone(candidate: str) -> bool:
    digits = re.sub(r"\D", "", re.sub(r"(?:x|ext\.?)\s*\d+$", "", candidate, flags=re.I))
    if not 10 <= len(digits) <= 15:
        return False
    covered = sum(h.end - h.start for h in find_dates(candidate))
    return covered < 0.6 * len(candidate)


def _name_candidates(lines: Sequence[Line]) -> list[tuple[float, Line]]:
    sizes = [ln.size for ln in lines if ln.size]
    biggest = max(sizes) if sizes else None
    scored: list[tuple[float, Line]] = []
    for index, line in enumerate(lines):
        text = _CREDENTIALS.sub("", line.text.strip())
        tokens = text.split()
        if not 2 <= len(tokens) <= 4 or len(text) > 40 or line.bullet:
            continue
        if any(ch.isdigit() or ch in "@/|:,&" for ch in text) or text.lower() in _NOT_NAMES:
            continue
        lowered = {t.lower().strip(".") for t in tokens}
        if lowered & (TITLE_WORDS | COMPANY_WORDS) or heading_kind(text):
            continue
        if not all(_NAME_TOKEN.match(t) for t in tokens):
            continue
        if not (
            text.isupper()
            or all(
                t[0].isupper()
                or t.lower() in {"de", "van", "von", "der", "den", "da", "di", "la", "del", "bin", "al"}
                for t in tokens
            )
        ):
            continue
        score = 0.5 + (0.15 if index == 0 else 0.0)
        if biggest and line.size and line.size >= 0.99 * biggest and biggest > (sizes[0] if sizes else 0) * 0:
            score += 0.2
        if line.bold:
            score += 0.05
        scored.append((score, line))
    return scored


def parse_contact(
    sections: Sequence[Section],
    annotations: Sequence[LinkAnnotation],
    lines_by_key: dict[tuple[int, int], Line],
    policy: Policy,
) -> Contact:
    scope = in_scope(sections)
    lines = [ln for s in scope for ln in ([s.heading] if s.kind == "contact" and s.heading else []) + s.body]
    # Names sit above the first heading of a column; try that block only.
    head_lines = [ln for s in scope if s.kind == "header" for ln in s.body]

    emails: list[Field[str]] = []
    phones: list[Field[str]] = []
    links: list[Field[Link]] = []
    location: Field[str] | None = None
    seen: set[str] = set()

    for line in lines:
        text = line.text
        taken: list[tuple[int, int]] = []
        for m in _EMAIL.finditer(text):
            taken.append(m.span())
            value = m.group().lower().rstrip(_TRAILING)
            if value not in seen:
                seen.add(value)
                emails.append(make_field(value, 0.98, evidence_of([line], m.group())))
        for m in _URL.finditer(_mask(text, taken)):
            taken.append(m.span())
            url = _clean_url(m.group())
            if url.lower() not in seen:
                seen.add(url.lower())
                links.append(make_field(Link(url, link_kind(url)), 0.95, evidence_of([line], url)))
        for m in _PHONE.finditer(_mask(text, taken)):
            if _is_phone(m.group()):
                taken.append(m.span())
                value = m.group().strip()
                digits = re.sub(r"\D", "", value)
                if digits not in seen:
                    seen.add(digits)
                    phones.append(make_field(value, 0.9, evidence_of([line], value)))
        if location is None:
            rest = _mask(text, taken)
            found = LOCATION.search(rest)
            if found and not (set(found.group("city").lower().split()) & (TITLE_WORDS | COMPANY_WORDS)):
                place = re.sub(r"\s+\d{5}(?:-\d{4})?$", "", found.group("place"))
                location = make_field(place, 0.85, evidence_of([line], found.group("place")))
            elif (remote := REMOTE.search(rest)) is not None:
                location = make_field(remote.group().strip(), 0.7, evidence_of([line], remote.group()))

    links += _annotation_links(annotations, lines, lines_by_key, {f.value.url.lower() for f in links})

    name_scope = head_lines or lines
    candidates = _name_candidates(name_scope[:12])
    name: Field[str] | None = None
    if candidates:
        best_score, best = max(candidates, key=lambda c: (c[0], -c[1].number))
        value = _CREDENTIALS.sub("", best.text.strip())
        name = make_field(value, best_score, evidence_of([best], value))

    return Contact(
        name=policy.admit("contact.name", name),
        emails=tuple(emails),
        phones=tuple(phones),
        links=tuple(links),
        location=policy.admit("contact.location", location),
    )


def _annotation_links(
    annotations: Sequence[LinkAnnotation],
    scope_lines: Sequence[Line],
    by_key: dict[tuple[int, int], Line],
    known: set[str],
) -> list[Field[Link]]:
    """Hyperlinks stored outside the text layer ("LinkedIn" with an invisible URL)."""
    out: list[Field[Link]] = []
    in_scope_keys = {ln.key for ln in scope_lines}
    for a in annotations:
        if not a.uri.lower().startswith(("http://", "https://")) or a.uri.lower() in known:
            continue
        line: Line | None = None
        if a.line is not None:
            line = by_key.get((a.page, a.line))
        else:
            best = 0.0
            for cand in scope_lines:
                if cand.page != a.page:
                    continue
                overlap_y = min(cand.bottom, a.bottom) - max(cand.top, a.top)
                overlap_x = min(cand.x1, a.x1) - max(cand.x0, a.x0)
                if overlap_y > 0 and overlap_x > 0 and overlap_y * overlap_x > best:
                    best, line = overlap_y * overlap_x, cand
        if line is None or line.key not in in_scope_keys:
            continue
        known.add(a.uri.lower())
        out.append(make_field(Link(a.uri, link_kind(a.uri)), 0.95, evidence_of([line], line.text)))
    return out
