from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from resume_parser.dates import find_dates, month_label

AS_OF = 2026 * 12 + 5  # June 2026


def span(text: str, as_of: int | None = AS_OF) -> tuple[str, str] | None:
    hits = find_dates(text)
    assert len(hits) == 1, hits
    months = hits[0].months(as_of)
    return None if months is None else (month_label(months[0]), month_label(months[1]))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Jan 2020 - Mar 2021", ("2020-01", "2021-03")),
        ("January 2020 – March 2021", ("2020-01", "2021-03")),
        ("01/2020 - 03/2021", ("2020-01", "2021-03")),
        ("2020-01 to 2021-03", ("2020-01", "2021-03")),
        ("Sept 2019 — Present", ("2019-09", "2026-06")),
        ("Jan 2020 – Current", ("2020-01", "2026-06")),
        ("Summer 2021", ("2021-06", "2021-08")),
        ("March – June 2018", ("2018-03", "2018-06")),
        ("Jan 2020 \u2013 Mar 2021", ("2020-01", "2021-03")),
        ("Jan 2020 \u2212 Mar 2021", ("2020-01", "2021-03")),
    ],
)
def test_formats(text: str, expected: tuple[str, str]) -> None:
    assert span(text) == expected


def test_year_only_range_is_whole_years_and_flagged_approximate() -> None:
    (hit,) = find_dates("2019 - 2021")
    assert hit.approximate and hit.precision == "year"
    assert hit.months(AS_OF) is not None
    first, last = hit.months(AS_OF)  # type: ignore[misc]
    assert last - first + 1 == 24
    assert month_label(first) == "2019-01" and month_label(last) == "2020-12"


def test_consecutive_year_ranges_do_not_overlap() -> None:
    (a,) = find_dates("2019 - 2021")
    (b,) = find_dates("2021 - 2023")
    assert a.months(AS_OF)[1] < b.months(AS_OF)[0]  # type: ignore[index]


def test_winter_crosses_the_year_boundary() -> None:
    assert span("Winter 2020") == ("2020-12", "2021-02")


@pytest.mark.parametrize(
    "text",
    [
        "Call 555-2015 now",
        "Budget grew 20% in FY2020",
        "Order #2019-14",
        "Version 3.2019",
        "2019 - 2018",  # reversed: unknowable, so dropped rather than guessed
    ],
)
def test_things_that_are_not_dates(text: str) -> None:
    hits = find_dates(text)
    assert not hits or all(h.months(AS_OF) is None for h in hits)


def test_present_without_reference_is_unknowable() -> None:
    (hit,) = find_dates("Jan 2020 - Present")
    assert hit.months(None) is None


@given(
    y1=st.integers(1990, 2030),
    m1=st.integers(1, 12),
    length=st.integers(0, 240),
    style=st.sampled_from(["%b %Y", "%B %Y", "%m/%Y", "%Y-%m"]),
    dash=st.sampled_from([" - ", " – ", " — ", " to ", "-", "–"]),
)
def test_range_round_trip(y1: int, m1: int, length: int, style: str, dash: str) -> None:
    """Whatever way a range is printed, the months that come back are the months that went in."""
    import datetime as dt

    start = y1 * 12 + m1 - 1
    end = start + length

    def fmt(index: int) -> str:
        return dt.date(index // 12, index % 12 + 1, 1).strftime(style)

    if style == "%Y-%m" and dash.strip() == "-":
        dash = " to "  # "2020-01-2021-03" is not something anyone writes
    text = f"{fmt(start)}{dash}{fmt(end)}"
    hits = find_dates(text)
    assert len(hits) == 1
    assert hits[0].months(None) == (start, end)
