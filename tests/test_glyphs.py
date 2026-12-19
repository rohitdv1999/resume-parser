from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from resume_parser.layout.glyphs import join_wrapped, normalize_text, split_marker


@pytest.mark.parametrize(
    ("raw", "bullet", "text"),
    [
        ("• Built a thing", True, "Built a thing"),
        ("(cid:127) Built a thing", True, "Built a thing"),
        ("– Built a thing", True, "Built a thing"),
        ("\uf0b7 Built a thing", True, "Built a thing"),
        ("* Built a thing", True, "Built a thing"),
        ("Built a thing", False, "Built a thing"),
        ("2021 results were strong", False, "2021 results were strong"),
        ("-5 percent change", False, "-5 percent change"),
    ],
)
def test_split_marker(raw: str, bullet: bool, text: str) -> None:
    assert split_marker(raw) == (bullet, text)


def test_symbol_font_first_glyph_is_a_bullet() -> None:
    # ZapfDingbats draws a bullet, but text extraction reports a letter.
    assert split_marker("l Built a thing", symbolic_first=True) == (True, "Built a thing")
    assert split_marker("l Built a thing") == (False, "l Built a thing")


def test_ligatures_and_invisible_characters_are_normalised() -> None:
    assert normalize_text("e\ufb03cient \u200bwork\u00ad") == "efficient work"


@pytest.mark.parametrize(
    ("a", "b", "joined"),
    [
        ("scal-", "able services", "scalable services"),
        ("built", "a pipeline", "built a pipeline"),
        ("cross-", "functional teams", "cross-functional teams"),
        ("end-", "to-end", "end-to-end"),
    ],
)
def test_join_wrapped(a: str, b: str, joined: str) -> None:
    assert join_wrapped(a, b) == joined


@given(
    st.lists(st.from_regex(r"[A-Za-z]{1,12}", fullmatch=True), min_size=2, max_size=12),
    st.integers(1, 5),
)
def test_joining_never_loses_or_invents_letters(words: list[str], width: int) -> None:
    """Re-wrapping a sentence at any width and joining it keeps every letter."""
    lines = [" ".join(words[i : i + width]) for i in range(0, len(words), width)]
    out = lines[0]
    for line in lines[1:]:
        out = join_wrapped(out, line)
    assert out.replace(" ", "").replace("-", "") == "".join(words)
