"""Names: letters with accents, particles, and credentials after the name."""

import pytest

from resume_parser import parse_bytes

BODY = "\nm@example.com\n\nWORK HISTORY\nAcme Corp\nData Analyst\nJan 2019 - Mar 2020\n- Built dashboards\n"


def name_of(first_line: str) -> str | None:
    field = parse_bytes((first_line + BODY).encode(), filename="resume.txt").contact.name
    return field.value if field else None


@pytest.mark.parametrize(
    "name",
    ["Maria García", "José Núñez", "Łukasz Żak", "Anne-Marie O'Neil", "R. K. Narayan", "Ludwig van der Berg"],
)
def test_names_are_read_as_written(name: str) -> None:
    assert name_of(name) == name


def test_credentials_are_not_part_of_the_name() -> None:
    assert name_of("Maria Garcia, MBA") == "Maria Garcia"
    assert name_of("Wei Chen, Ph.D., PMP") == "Wei Chen"


@pytest.mark.parametrize("line", ["Enjoys working daily", "Data Analyst", "Page 1 of 2"])
def test_other_first_lines_are_not_names(line: str) -> None:
    assert name_of(line) is None
