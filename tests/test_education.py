from __future__ import annotations

from resume_parser import parse_bytes


def education(text: str):  # type: ignore[no-untyped-def]
    return parse_bytes(("Dana Whitfield\n\nEDUCATION\n" + text).encode(), "r.txt").education


def test_degree_field_dates_and_gpa() -> None:
    (entry,) = education(
        "Springfield State University\nB.S. in Computer Science\n2014 - 2018\nGPA: 3.8/4.0\n"
    )
    assert entry.institution and entry.institution.value == "Springfield State University"
    assert entry.degree and entry.degree.value == "B.S."
    assert entry.field_of_study and entry.field_of_study.value == "Computer Science"
    assert entry.dates and (entry.dates.value.start, entry.dates.value.end) == ("2014", "2018")
    assert entry.gpa and entry.gpa.value == "3.8/4.0"


def test_degree_and_school_on_one_comma_separated_line() -> None:
    (entry,) = education("B.S. in Computer Science, Springfield State University   2014 - 2018\n")
    assert entry.institution and entry.institution.value == "Springfield State University"
    assert entry.field_of_study and entry.field_of_study.value == "Computer Science"


def test_a_school_name_wrapped_in_a_narrow_column_is_rejoined() -> None:
    (entry,) = education("Ph.D. in Statistics, Springfield State\nUniversity\n2016 - 2018\n")
    assert entry.institution and entry.institution.value == "Springfield State University"


def test_a_school_after_a_gpa_line_starts_a_new_entry() -> None:
    first, second = education(
        "Cedar Valley College\nB.A. in Economics\nGPA: 3.4/4.0\n"
        "Westbrook Polytechnic\nM.S. in Computer Engineering\n"
    )
    assert first.gpa and first.gpa.value == "3.4/4.0"
    assert second.institution and second.institution.value == "Westbrook Polytechnic"
    assert second.gpa is None


def test_two_schools_are_two_entries() -> None:
    entries = education(
        "Granite Peak University\nM.S. in Statistics\nCedar Valley College\nB.A. in Economics\n"
    )
    assert [e.institution.value for e in entries if e.institution] == [
        "Granite Peak University",
        "Cedar Valley College",
    ]
