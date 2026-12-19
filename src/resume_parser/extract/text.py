"""Plain-text résumés."""

from __future__ import annotations

from ..errors import MalformedFile
from ..layout.glyphs import normalize_text, split_marker
from ..model import Document, Line, PageInfo, SourceKind

_BLANK_GAP = 12.0
_TAB_WIDTH = 4


def decode(data: bytes) -> str:
    """Decode bytes as UTF-8, falling back to cp1252; refuse binary payloads."""
    if b"\x00" in data[:4096]:
        raise MalformedFile("file contains NUL bytes; it is not a text résumé")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def extract_text(data: bytes) -> Document:
    """One line per non-blank source line; blank lines become ``gap_before``."""
    lines: list[Line] = []
    gap = 0.0
    number = 0
    for row_index, source in enumerate(decode(data).splitlines()):
        expanded = source.expandtabs(_TAB_WIDTH).rstrip()
        if not expanded.strip():
            gap += _BLANK_GAP
            continue
        number += 1
        indent = len(expanded) - len(expanded.lstrip())
        bullet, rest = split_marker(expanded.strip())
        lines.append(
            Line(
                page=1,
                number=number,
                raw=source.strip(),
                text=normalize_text(rest),
                bullet=bullet,
                x0=float(len(expanded) - len(rest.strip()) if bullet else indent),
                x1=float(len(expanded)),
                top=float(row_index),
                bottom=float(row_index + 1),
                gap_before=gap,
            )
        )
        gap = 0.0
    return Document(
        kind=SourceKind.TEXT,
        pages=(PageInfo(1, 0.0, 0.0),),
        lines=lines,
        extractor="text",
    )
