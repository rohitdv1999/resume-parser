from __future__ import annotations

from datetime import date

from resume_parser import ParseOptions, parse_bytes


def parse(text: str):  # type: ignore[no-untyped-def]
    return parse_bytes(text.encode(), "r.txt", options=ParseOptions(as_of=date(2026, 6, 1)))


def test_every_line_is_either_used_removed_or_listed() -> None:
    text = (
        "Dana Whitfield\ndana@example.com\n\nEXPERIENCE\nEngineer, Northwind Systems  Mar 2021 - Present\n"
        "- Built billing\nA stray sentence that belongs to nothing at all in this resume.\n"
    )
    k = parse(text).conservation
    assert k.assigned_lines + len(k.removed) + len(k.unassigned) == k.total_lines


def test_a_line_that_fits_nowhere_is_reported_with_its_reason() -> None:
    text = (
        "Dana Whitfield\ndana@example.com\n\nEXPERIENCE\nEngineer, Northwind Systems  Mar 2021 - Present\n"
        "- Built billing\n\nINTERESTS\nCompetitive origami and long-distance kayaking\n"
    )
    k = parse(text).conservation
    unassigned = {r.text: r.reason for r in k.unassigned}
    assert unassigned["Competitive origami and long-distance kayaking"] == "unparsed_section"
    assert 0.0 < k.unassigned_char_ratio < 1.0


def test_decoration_is_removed_and_counted() -> None:
    k = parse(
        "Dana Whitfield\n\nEXPERIENCE\n--------------------\nEngineer, X Corp  2020 - 2022\n"
    ).conservation
    assert any(r.reason == "decoration" for r in k.removed)
