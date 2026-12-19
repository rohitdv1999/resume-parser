"""Shared fixtures: small documents built in memory, so no binary files are committed."""

from __future__ import annotations

import io
from collections.abc import Sequence

import pytest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas

RESUME_TEXT = """\
Dana Whitfield
dana.whitfield@example.com | (512) 555-0143 | Austin, TX | linkedin.com/in/danawhitfield

SUMMARY
Backend engineer who likes small, well-tested services.

EXPERIENCE
Senior Engineer, Northwind Systems          Mar 2021 - Present
- Built the billing pipeline in Python and PostgreSQL
- Cut deploy time from 40 to 12 minutes

Software Engineer, Harbor Analytics         Jun 2018 - Feb 2021
- Wrote the ingestion service in Go

EDUCATION
B.S. in Computer Science, Springfield State University   2014 - 2018

SKILLS
Python, Go, PostgreSQL, Docker
"""


def make_pdf(pages: Sequence[Sequence[tuple[float, float, str]]], *, bold_first: bool = False) -> bytes:
    """A PDF with one text object per ``(x, y_from_top, text)`` entry."""
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=letter)
    for page in pages:
        for index, (x, y, text) in enumerate(page):
            canvas.setFont("Helvetica-Bold" if bold_first and index == 0 else "Helvetica", 10)
            canvas.drawString(x, letter[1] - y, text)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def make_text_pdf(lines: list[str], *, x: float = 72, step: float = 14) -> bytes:
    return make_pdf([[(x, 72 + i * step, line) for i, line in enumerate(lines)]])


@pytest.fixture
def resume_text() -> bytes:
    return RESUME_TEXT.encode()
