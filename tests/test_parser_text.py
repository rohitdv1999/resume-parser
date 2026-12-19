"""End to end on plain text: what comes out, where it points, and that it is stable."""

from __future__ import annotations

import json
import random
import re
from datetime import date

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from conftest import RESUME_TEXT
from resume_parser import ParseOptions, ResumeParserError, parse_bytes, to_json

AS_OF = ParseOptions(as_of=date(2026, 6, 1))


def parse(text: str, options: ParseOptions = AS_OF):  # type: ignore[no-untyped-def]
    return parse_bytes(text.encode(), "resume.txt", options=options)


def test_fields_and_evidence() -> None:
    r = parse(RESUME_TEXT)
    assert r.contact.name and r.contact.name.value == "Dana Whitfield"
    assert [f.value for f in r.contact.emails] == ["dana.whitfield@example.com"]
    assert [f.value for f in r.contact.phones] == ["(512) 555-0143"]
    assert r.contact.location and r.contact.location.value == "Austin, TX"
    first, second = r.experience
    assert first.title and first.title.value == "Senior Engineer"
    assert first.company and first.company.value == "Northwind Systems"
    assert first.dates and first.dates.value.current and first.dates.value.start == "2021-03"
    assert [b.value for b in second.bullets] == ["Wrote the ingestion service in Go"]
    assert r.education[0].institution and "Springfield State University" in r.education[0].institution.value


def test_every_field_points_at_the_line_it_came_from() -> None:
    r = parse(RESUME_TEXT)
    lines = [ln for ln in RESUME_TEXT.splitlines() if ln.strip()]  # line numbers skip blank lines
    title = r.experience[0].title
    assert title is not None
    ev = title.evidence[0]
    assert ev.page == 1
    assert lines[ev.line - 1].strip() == ev.text.strip()
    assert "Senior Engineer" in ev.text


def test_total_experience_counts_each_month_once() -> None:
    text = RESUME_TEXT.replace("Jun 2018 - Feb 2021", "Jun 2018 - Jun 2021")  # overlaps by 4 months
    summary = parse(text).experience_summary
    assert summary is not None
    # Jun 2018 .. Jun 2026 inclusive, with the overlap counted once.
    assert summary.value.total_months == (2026 * 12 + 5) - (2018 * 12 + 5) + 1
    assert [(o.start, o.end) for o in summary.value.overlaps] == [("2021-03", "2021-06")]


def test_gap_is_reported_not_filled() -> None:
    text = RESUME_TEXT.replace("Jun 2018 - Feb 2021", "Jun 2018 - Feb 2020")
    summary = parse(text).experience_summary
    assert summary is not None
    assert [(g.start, g.end) for g in summary.value.gaps] == [("2020-03", "2021-02")]


def test_present_needs_a_reference_and_says_which_one_it_used() -> None:
    explicit = parse(RESUME_TEXT).experience_summary
    assert explicit is not None and explicit.value.as_of_source == "argument"
    implicit = parse(RESUME_TEXT, ParseOptions()).experience_summary
    assert implicit is not None and implicit.value.as_of_source == "document"


def test_references_email_is_not_attributed_to_the_candidate() -> None:
    text = RESUME_TEXT + "\nREFERENCES\nAvery Stone, avery.stone@example.com, former manager\n"
    r = parse(text)
    assert [f.value for f in r.contact.emails] == ["dana.whitfield@example.com"]


def test_blank_beats_wrong() -> None:
    """A line the parser cannot place with confidence is withheld and reported, not guessed."""
    text = "Dana Whitfield\n\nEXPERIENCE\nSome Company\n- did things\n"
    r = parse(text)
    assert not r.experience or all(e.dates is None for e in r.experience)
    assert r.experience_summary is None


def test_same_bytes_same_json() -> None:
    assert to_json(parse(RESUME_TEXT)) == to_json(parse(RESUME_TEXT))


def test_json_is_plain_and_complete() -> None:
    data = json.loads(to_json(parse(RESUME_TEXT)))
    assert {"contact", "experience", "education", "skills", "conservation", "source"} <= data.keys()
    assert data["source"]["kind"] == "text"


@settings(max_examples=40, deadline=None)
@given(st.randoms(use_true_random=False))
def test_section_order_does_not_change_the_content(rnd: random.Random) -> None:
    """Reordering the sections of a resume must not change what is extracted from them."""
    head, *blocks = re.split(r"\n(?=[A-Z]{5,}\n)", RESUME_TEXT)  # split before each heading
    shuffled = blocks[:]
    rnd.shuffle(shuffled)
    a, b = parse(RESUME_TEXT), parse("\n".join([head, *shuffled]))
    assert [(e.title and e.title.value, e.company and e.company.value) for e in a.experience] == [
        (e.title and e.title.value, e.company and e.company.value) for e in b.experience
    ]
    assert {f.value.name for f in a.skills} == {f.value.name for f in b.skills}
    assert a.experience_summary and b.experience_summary
    assert a.experience_summary.value.total_months == b.experience_summary.value.total_months


@settings(max_examples=40, deadline=None)
@given(st.text(max_size=400))
def test_arbitrary_text_never_crashes_and_stays_deterministic(text: str) -> None:
    """Whatever the input, the result is a typed refusal or the same JSON every time."""
    if "\x00" in text:
        return
    outcomes = []
    for _ in range(2):
        try:
            outcomes.append(to_json(parse(text)))
        except ResumeParserError as exc:
            outcomes.append(exc.code)
    assert outcomes[0] == outcomes[1]


@pytest.mark.parametrize("junk", ["\x00\x01", ""])
def test_unusable_text_is_refused_not_emptied(junk: str) -> None:
    with pytest.raises(ResumeParserError):
        parse_bytes(junk.encode(), "x.txt")
