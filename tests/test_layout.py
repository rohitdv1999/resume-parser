"""Reading order, wrapped bullets and page furniture, on small hand-built PDFs."""

from __future__ import annotations

from conftest import make_pdf
from resume_parser import ParseOptions, parse_bytes


def lines_of(data: bytes) -> list[str]:
    """Logical lines in reading order, via the public conservation report."""
    from resume_parser.extract import extract_document
    from resume_parser.layout import prepare_lines
    from resume_parser.limits import Deadline, Limits

    document = extract_document(data, "x.pdf", Limits(), Deadline(20))
    return [line.text for line in prepare_lines(document)]


def two_columns() -> bytes:
    left = [
        "EXPERIENCE",
        "Engineer, Northwind Systems",
        "Mar 2021 - Present",
        "- Built billing",
        "- Cut deploy time",
    ]
    right = [
        "SKILLS",
        "Python, Go, PostgreSQL",
        "EDUCATION",
        "B.S. Computer Science",
        "2014 - 2018",
    ]
    page = [(54, 90 + i * 14, t) for i, t in enumerate(left)]
    page += [(330, 97 + i * 14, t) for i, t in enumerate(right)]  # offset: rows do not line up
    page += [(54, 60, "Dana Whitfield")]
    return make_pdf([page])


def test_columns_are_read_one_after_the_other() -> None:
    out = lines_of(two_columns())
    assert out.index("Dana Whitfield") < out.index("EXPERIENCE")
    assert out.index("- Cut deploy time".lstrip("- ")) < out.index("SKILLS")
    assert out.index("SKILLS") < out.index("2014 - 2018")


def test_a_row_with_a_right_aligned_date_is_not_split_into_columns() -> None:
    rows = [
        (54, 90, "Senior Engineer, Northwind Systems"),
        (470, 90, "2021 - Present"),
        (54, 140, "Software Engineer, Harbor Analytics"),
        (470, 140, "2018 - 2021"),
    ]
    out = lines_of(make_pdf([rows]))
    assert any("Northwind Systems" in ln and "2021 - Present" in ln for ln in out)


def test_wrapped_bullet_is_one_logical_line() -> None:
    page = [
        (54, 90, "EXPERIENCE"),
        (54, 110, "Engineer, Northwind Systems  Mar 2021 - Present"),
        (54, 130, "\u2022 Built the billing pipeline for invoices and"),
        (66, 142, "refunds across three regions"),
        (54, 160, "\u2022 Cut deploy time"),
    ]
    out = lines_of(make_pdf([page]))
    assert "Built the billing pipeline for invoices and refunds across three regions" in out
    assert "Cut deploy time" in out


def test_hyphenated_wrap_is_rejoined() -> None:
    page = [
        (54, 90, "EXPERIENCE"),
        (54, 130, "\u2022 Designed a scal-"),
        (66, 142, "able ingestion service"),
    ]
    assert "Designed a scalable ingestion service" in lines_of(make_pdf([page]))


def test_repeated_header_and_page_numbers_are_removed_and_accounted_for() -> None:
    def page(n: int, body: str) -> list[tuple[float, float, str]]:
        return [(54, 30, "Dana Whitfield - Resume"), (54, 300, body), (300, 760, f"Page {n}")]

    data = make_pdf([page(1, "Senior Engineer"), page(2, "Software Engineer")])
    out = lines_of(data)
    assert "Page 1" not in out and "Page 2" not in out
    assert out.count("Dana Whitfield - Resume") <= 1
    resume = parse_bytes(data, "x.pdf", options=ParseOptions())
    reasons = {r.reason for r in resume.conservation.removed}
    assert "page_number" in reasons
