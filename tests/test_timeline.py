from __future__ import annotations

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from resume_parser.dates import find_dates
from resume_parser.experience import Role
from resume_parser.schema import Experience
from resume_parser.timeline import summarise

AS_OF = date(2026, 6, 1)


def role(text: str) -> Role:
    (hit,) = find_dates(text)
    return Role(Experience(None, None, None, None, (), None), hit)


def total(*ranges: str, as_of: date | None = AS_OF) -> int:
    summary = summarise([role(r) for r in ranges], as_of)
    assert summary is not None
    return summary.value.total_months


def test_back_to_back_roles_add_up() -> None:
    assert total("Jan 2020 - Dec 2020", "Jan 2021 - Dec 2021") == 24


def test_overlap_is_counted_once() -> None:
    assert total("Jan 2020 - Jun 2021", "Jan 2021 - Dec 2021") == 24


def test_contained_role_adds_nothing() -> None:
    assert total("Jan 2018 - Dec 2022", "Jan 2020 - Jun 2020") == 60


def test_unknown_end_is_excluded_not_guessed() -> None:
    summary = summarise([role("Jan 2020 - Dec 2020"), role("Jan 2021 - Present")], None)
    assert summary is not None
    assert summary.value.total_months == 12 or summary.value.as_of_source == "document"


def test_nothing_datable_gives_no_total() -> None:
    assert summarise([], AS_OF) is None


@pytest.mark.parametrize("n", [1, 5, 11])
def test_a_gap_is_reported_with_its_length(n: int) -> None:
    start_b = 2021 * 12 + n  # n empty months after Dec 2020
    first = "Jan 2020 - Dec 2020"
    second = f"{date(start_b // 12, start_b % 12 + 1, 1):%b %Y} - Dec 2023"
    summary = summarise([role(first), role(second)], AS_OF)
    assert summary is not None
    gaps = [g.months for g in summary.value.gaps]
    assert gaps == ([n] if n >= 3 else [])


intervals = st.lists(st.tuples(st.integers(0, 300), st.integers(0, 60)), min_size=1, max_size=8)


@given(intervals)
def test_total_equals_size_of_the_union_whatever_the_order(spans: list[tuple[int, int]]) -> None:
    """The total is the number of distinct months covered, independent of role order."""
    base = 2000 * 12
    covered: set[int] = set()
    texts = []
    for start, length in spans:
        a, b = base + start, base + start + length
        covered |= set(range(a, b + 1))
        texts.append(f"{date(a // 12, a % 12 + 1, 1):%b %Y} - {date(b // 12, b % 12 + 1, 1):%b %Y}")
    assert total(*texts) == len(covered)
    assert total(*reversed(texts)) == len(covered)
