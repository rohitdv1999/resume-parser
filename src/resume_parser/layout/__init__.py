"""Layout normalisation: from physical lines to the logical lines parsers read."""

from __future__ import annotations

from ..model import Document, Line, SourceKind
from .furniture import find_furniture, is_decoration
from .wrap import merge_wrapped

__all__ = ["prepare_lines"]


def prepare_lines(document: Document) -> list[Line]:
    """Drop furniture, merge wrapped bullets, drop empty lines.

    Everything removed is recorded in ``document.removed`` with its reason, so
    the conservation report can show that nothing vanished without a trace.
    """
    document.removed = dict(find_furniture(document))
    kept = [ln for ln in document.lines if ln.key not in document.removed]
    if document.kind is not SourceKind.DOCX:
        kept = merge_wrapped(kept, document.kind)
    logical: list[Line] = []
    for line in kept:
        if is_decoration(line):
            document.removed[line.key] = "decoration"
        else:
            logical.append(line)
    return logical
