"""Skill extraction with word-boundary safety.

Naive substring matching turns "Go-to-market" into Go, "Series C" into C, "Excel
at writing" into Excel, and ``ASP.NET`` into ``.NET``. The rules here are the
cheap, explicit ones that stop each of those:

* every alias is matched on whole-token boundaries, with ``+``, ``#`` and a
  following ``-letter`` counting as part of the token;
* an *ambiguous* skill must be capitalised exactly and have a reason to be a
  skill: it sits in a skills list, or follows a cue ("experience with", "written
  in"), or is a neighbour of an unambiguous skill ("Python, Go, SQL");
* a one-letter skill (C, R) is only accepted inside a skills list.

Skills come from a skills section (``listed``) and, more weakly, from running
text in experience and projects (``mentioned``). Items in a skills list that the
taxonomy does not know are kept as written, with lower confidence, because a
taxonomy of 100 names must not silence the other 900.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from .model import Line
from .policy import Policy
from .schema import Field, Skill, evidence_of, make_field
from .sections import Section
from .taxonomy import BY_ALIAS, TAXONOMY

_LEFT = r"(?<![A-Za-z0-9_])"
_RIGHT = r"(?![A-Za-z0-9_+#]|-[A-Za-z])"


def _alternation(aliases: Iterable[str]) -> str:
    return "|".join(re.escape(a) for a in sorted(aliases, key=len, reverse=True))


_SAFE = re.compile(
    _LEFT + "(?:" + _alternation(a for d in TAXONOMY if not d.ambiguous for a in d.aliases) + ")" + _RIGHT,
    re.I,
)
_AMBIGUOUS = re.compile(
    _LEFT
    + "(?:"
    + _alternation(d.name for d in TAXONOMY if d.ambiguous)
    + "|"
    + _alternation(
        a for d in TAXONOMY if d.ambiguous for a in d.aliases if a != d.name.lower() and len(a) > 1
    )
    + ")"
    + _RIGHT
)
_CUE = re.compile(
    r"(?:experience|proficien\w*|knowledge|familiar\w*|skilled|expert\w*|expertise|using|"
    r"written|built|developed|implemented|coded|programming|languages?|stack|tools?)"
    r"\s+(?:(?:in|with|of|on|using)\s+)?(?:[\w+#./-]+,?\s+){0,2}$",
    re.I,
)
_SEPARATORS = re.compile(r"[,;|•·/\u2022]|\band\b|\bor\b|\bwith\b", re.I)
_LABEL = re.compile(r"^\s*[A-Za-z][A-Za-z &/+-]{1,30}:\s+")
_LEVEL_WORDS = frozenset(
    {"advanced", "intermediate", "beginner", "proficient", "expert", "basic", "familiar", "native",
     "fluent", "working", "knowledge", "experienced"}
)  # fmt: skip
_LISTED_CONFIDENCE = 0.95
_UNKNOWN_CONFIDENCE = 0.6
_MENTIONED_CONFIDENCE = 0.7


@dataclass(frozen=True, slots=True)
class SkillHit:
    name: str
    start: int
    end: int


_GAP_SIGNAL = re.compile(r"[,;/|•·&]|\b(?:and|or|with|plus)\b", re.I)


def _canonical(alias: str) -> str:
    return BY_ALIAS[alias.lower()].name


def _neighbour(text: str, start: int, end: int, safe: list[SkillHit]) -> bool:
    """Is an unambiguous skill next to ``text[start:end]``, across a list gap?"""
    for hit in safe:
        if hit.end <= start:
            gap = text[hit.end : start]
        elif hit.start >= end:
            gap = text[end : hit.start]
        else:
            continue
        joined = len(gap) <= 6 and gap.strip(" ,;/|•·&") in ("", "and", "or", "with", "plus")
        if joined and _GAP_SIGNAL.search(gap):
            return True
    return False


def find_skills(text: str, *, in_list: bool) -> list[SkillHit]:
    """Taxonomy skills in ``text``. ``in_list`` is True for a skills-section line."""
    safe = [SkillHit(_canonical(m.group()), m.start(), m.end()) for m in _SAFE.finditer(text)]
    hits = list(safe)
    for m in _AMBIGUOUS.finditer(text):
        definition = BY_ALIAS.get(m.group().lower())
        if definition is None or m.group() not in (definition.name, *definition.aliases):
            continue
        neighbour = _neighbour(text, m.start(), m.end(), safe)
        if definition.single_letter:
            accepted = in_list and (neighbour or _SEPARATORS.search(text) is not None)
        else:
            accepted = in_list or neighbour or bool(_CUE.search(text[max(0, m.start() - 48) : m.start()]))
        if accepted:
            hits.append(SkillHit(definition.name, m.start(), m.end()))
    return _non_overlapping(hits)


def _non_overlapping(hits: list[SkillHit]) -> list[SkillHit]:
    chosen: list[SkillHit] = []
    for hit in sorted(hits, key=lambda h: (h.start, -(h.end - h.start))):
        if chosen and hit.start < chosen[-1].end:
            continue
        chosen.append(hit)
    return chosen


def _items(text: str) -> list[tuple[int, str, str, bool]]:
    """``(offset, name, matched text, known)`` for one skills-list line."""
    label = _LABEL.match(text)
    offset = 0
    if label and len(label.group().split()) <= 5 and not find_skills(label.group(), in_list=True):
        offset = label.end()
    body = text[offset:]
    hits = find_skills(body, in_list=True)
    out = [(offset + h.start, h.name, body[h.start : h.end], True) for h in hits]
    words = body.split()
    prose = len(words) >= 9 and (body.rstrip().endswith(".") or not _SEPARATORS.search(body))
    if prose:
        return out
    masked = list(body)
    for h in hits:
        masked[h.start : h.end] = " " * (h.end - h.start)
    position = 0
    for fragment in re.split(r"[,;|•·]| / |\(|\)", "".join(masked)):
        start = position
        position += len(fragment) + 1
        item = fragment.strip(" .:-–—\t")
        low = item.lower()
        if (
            not item
            or len(item) > 32
            or len(item.split()) > 3
            or low in _LEVEL_WORDS
            or low in {"and", "or", "with", "etc", "etc.", "&"}
            or not any(ch.isalnum() for ch in item)
            or item[0] in "-–—"
        ):
            continue
        out.append((offset + start + max(fragment.find(item), 0), item, item, False))
    return sorted(out)


def parse_skills(sections: Sequence[Section], policy: Policy) -> tuple[Field[Skill], ...]:
    found: dict[str, Field[Skill]] = {}

    def add(line: Line, name: str, matched: str, known: bool, origin: str) -> None:
        key = name.lower()
        if key in found:
            return
        confidence = (
            _LISTED_CONFIDENCE
            if known and origin == "listed"
            else (_MENTIONED_CONFIDENCE if origin == "mentioned" else _UNKNOWN_CONFIDENCE)
        )
        admitted = policy.admit(
            "skills",
            make_field(Skill(name, known, origin), confidence, evidence_of([line], matched)),
        )
        if admitted is not None:
            found[key] = admitted

    for section in sections:
        if section.kind != "skills":
            continue
        for line in section.body:
            for _, name, matched, known in _items(line.text):
                add(line, name, matched, known, "listed")
    for section in sections:
        if section.kind not in ("experience", "projects", "summary"):
            continue
        for line in section.body:
            # Header lines ("Machine Learning Engineer") name a job, not a skill used in it.
            if section.kind != "summary" and not (line.bullet or len(line.text.split()) >= 9):
                continue
            for hit in find_skills(line.text, in_list=False):
                add(line, hit.name, line.text[hit.start : hit.end], True, "mentioned")
    return tuple(found.values())
