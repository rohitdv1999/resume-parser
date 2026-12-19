from __future__ import annotations

import pytest

from resume_parser.skills import find_skills


def names(text: str, *, in_list: bool = False) -> list[str]:
    return [h.name for h in find_skills(text, in_list=in_list)]


@pytest.mark.parametrize(
    "text",
    [
        "Led go-to-market planning for 12 launches",
        "Prepared Series C diligence materials",
        "Excel at cross-team communication",
        "Let's go over the plan",
        "Agile coach for two teams",
        "Worked with R&D and finance",
        "C-suite stakeholders",
    ],
)
def test_ambiguous_words_in_prose_are_not_skills(text: str) -> None:
    assert names(text) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Built services in Go and Python", {"Go", "Python"}),
        ("Proficient in Rust", {"Rust"}),
        ("Experience with Excel and SQL", {"Excel", "SQL"}),
        ("Wrote a parser in C++ and C#", {"C++", "C#"}),
        ("Migrated to .NET and ASP.NET", {".NET", "ASP.NET"}),
    ],
)
def test_real_uses_are_found(text: str, expected: set[str]) -> None:
    assert set(names(text)) >= expected


def test_single_letters_need_list_context() -> None:
    assert names("Python, R, C, Go", in_list=True) == ["Python", "R", "C", "Go"]
    assert "R" not in names("Plan R was approved")
    assert "C" not in names("Section C of the form")


def test_aliases_resolve_to_one_name() -> None:
    assert names("k8s and Postgres", in_list=True) == ["Kubernetes", "PostgreSQL"]


def test_word_boundaries() -> None:
    assert names("Javascripted nonsense, Pythonic style") == []
