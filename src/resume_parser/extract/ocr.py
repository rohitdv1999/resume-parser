"""The OCR seam.

OCR is deliberately not shipped: it drags in native binaries and models, and a
résumé parser that quietly depends on them stops being deterministic across
machines. What ships is the interface, so a caller who has an engine can plug it
in and get the same layout, section and evidence machinery as a native PDF.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol

from ..model import Word


class OcrEngine(Protocol):
    """Reads the pages of a PDF that have no text layer."""

    def read_pages(self, pdf: bytes, pages: Sequence[int]) -> Mapping[int, Sequence[Word]]:
        """Return recognised words per 1-based page number, positioned in PDF points.

        Pages the engine cannot read may be omitted; the parser reports them.
        """
        ...
