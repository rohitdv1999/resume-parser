"""Resource bounds for untrusted files.

A résumé parser sits behind an upload form, so every input is hostile until
proven otherwise. The limits are enforced at three points: before any parsing
(byte size, zip expansion), while reading (page count, words per page) and
between pipeline stages (wall-clock budget).

The time budget is cooperative: it is checked between pages and between
stages, so a single pathological page can overrun it by the cost of that page.
For a hard kill, run the parser in a subprocess; the budget keeps well-behaved
slow files from holding a worker.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from .errors import ParseTimeout


@dataclass(frozen=True, slots=True)
class Limits:
    max_bytes: int = 5_000_000
    max_pages: int = 10
    max_seconds: float = 20.0
    max_words_per_page: int = 6_000
    max_lines: int = 4_000
    #: Decompressed size allowed for a DOCX archive, as a guard against zip bombs.
    max_docx_expanded_bytes: int = 40_000_000


class Deadline:
    """A wall-clock budget that raises :class:`ParseTimeout` once spent."""

    def __init__(self, seconds: float) -> None:
        self._seconds = seconds
        self._end = time.monotonic() + seconds

    def check(self, stage: str) -> None:
        if time.monotonic() > self._end:
            raise ParseTimeout(f"time budget of {self._seconds:g}s spent during {stage}")
