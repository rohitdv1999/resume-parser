"""The corpus: seeded résumés in several layouts, each with its ground truth."""

from __future__ import annotations

import dataclasses
import json
import random
from collections.abc import Callable
from dataclasses import dataclass, replace

from .blocks import Composed, compose
from .render_docx import render_flow, render_table_sidebar
from .render_pdf import (
    LayoutOverflow,
    PdfStyle,
    render_sidebar,
    render_single_column,
    render_two_column,
)
from .render_text import render_text
from .truth import Truth, build_truth


@dataclass(frozen=True, slots=True)
class Sample:
    layout: str
    filename: str
    data: bytes
    truth: Truth

    def truth_json(self) -> str:
        """The ground truth behind this file, as JSON (for inspection and debugging)."""
        return json.dumps(dataclasses.asdict(self.truth), indent=2, sort_keys=True, default=sorted)


def _style(rng: random.Random, **overrides: object) -> PdfStyle:
    base = PdfStyle(
        family=rng.choice(("Helvetica", "Times")),
        size=rng.choice((10.0, 10.5, 11.0)),
        heading=rng.choice(("caps_rule", "title_bold", "caps_plain")),
        bullet=rng.choice(("dot", "dash", "square", "disc")),
    )
    return replace(base, **overrides)  # type: ignore[arg-type]


def _pdf_classic(c: Composed, rng: random.Random, truth: Truth) -> bytes:
    return render_single_column(c, _style(rng), truth.style["contact_sep"], center=rng.random() < 0.5)


def _pdf_compact(c: Composed, rng: random.Random, truth: Truth) -> bytes:
    style = _style(rng, size=9.5, hyphenate=True, leading=1.2, bullet=rng.choice(("dash", "dot")))
    return render_single_column(c, style, truth.style["contact_sep"], center=False)


def _pdf_long(c: Composed, rng: random.Random, truth: Truth) -> bytes:
    style = _style(rng, size=12.5, leading=1.55, furniture=True)
    return render_single_column(c, style, truth.style["contact_sep"], center=True)


def _shrinking(render: Callable[[PdfStyle], bytes], rng: random.Random) -> bytes:
    size = rng.choice((10.5, 10.0))
    while True:
        try:
            return render(_style(rng, size=size, bullet=rng.choice(("dot", "square"))))
        except LayoutOverflow:
            size -= 0.5
            if size < 7.5:
                raise


def _pdf_sidebar(c: Composed, rng: random.Random, truth: Truth) -> bytes:
    return _shrinking(lambda s: render_sidebar(c, s), rng)


def _pdf_two_column(c: Composed, rng: random.Random, truth: Truth) -> bytes:
    return _shrinking(lambda s: render_two_column(c, s, truth.style["contact_sep"]), rng)


def _docx_styled(c: Composed, rng: random.Random, truth: Truth) -> bytes:
    return render_flow(c, truth.style["contact_sep"], styled=True)


def _docx_plain(c: Composed, rng: random.Random, truth: Truth) -> bytes:
    return render_flow(c, truth.style["contact_sep"], styled=False, size=rng.choice((10.0, 11.0)))


def _docx_sidebar(c: Composed, rng: random.Random, truth: Truth) -> bytes:
    return render_table_sidebar(c)


def _txt_plain(c: Composed, rng: random.Random, truth: Truth) -> bytes:
    return render_text(
        c, marker=rng.choice(("-", "*", "•")), underline=rng.random() < 0.5, indent_entries=False
    )


def _txt_indented(c: Composed, rng: random.Random, truth: Truth) -> bytes:
    return render_text(c, marker="-", underline=True, indent_entries=True)


#: name -> (extension, renderer, entry-header orders that fit its width)
LAYOUTS: dict[str, tuple[str, Callable[[Composed, random.Random, Truth], bytes], tuple[str, ...]]] = {
    "pdf_classic": ("pdf", _pdf_classic, ("title_first", "company_first", "stacked", "inline_at")),
    "pdf_compact": ("pdf", _pdf_compact, ("title_first", "company_first", "stacked")),
    "pdf_long": ("pdf", _pdf_long, ("title_first", "company_first", "stacked")),
    "pdf_sidebar": ("pdf", _pdf_sidebar, ("company_first", "stacked")),
    "pdf_two_column": ("pdf", _pdf_two_column, ("company_first", "stacked")),
    "docx_styled": ("docx", _docx_styled, ("title_first", "company_first", "stacked", "inline_at")),
    "docx_plain": ("docx", _docx_plain, ("title_first", "company_first", "stacked")),
    "docx_sidebar": ("docx", _docx_sidebar, ("company_first", "stacked")),
    "txt_plain": ("txt", _txt_plain, ("title_first", "company_first", "stacked", "inline_at")),
    "txt_indented": ("txt", _txt_indented, ("title_first", "company_first", "stacked")),
}


def make_sample(seed: int, layout: str) -> Sample:
    """One résumé: its truth is built from ``seed``, then drawn in ``layout``."""
    extension, render, orders = LAYOUTS[layout]
    truth = build_truth(seed)
    rng = random.Random(seed * 31 + 5)
    if truth.style["order"] not in orders:
        truth.style["order"] = rng.choice(orders)
    composed = compose(truth)
    return Sample(layout, f"synthetic_{seed}_{layout}.{extension}", render(composed, rng, truth), truth)


def generate(count: int, seed: int) -> list[Sample]:
    """``count`` samples cycling through the layouts, seeds ``seed .. seed + count - 1``."""
    names = list(LAYOUTS)
    return [make_sample(seed + i, names[i % len(names)]) for i in range(count)]
