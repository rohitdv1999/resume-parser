"""DOCX writers built on python-docx."""

from __future__ import annotations

import datetime as dt
import io

from docx import Document
from docx.document import Document as DocumentType
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.shared import Inches, Pt
from docx.table import _Cell
from docx.text.paragraph import Paragraph

from .blocks import Block, Bullet, Composed, Entry, Heading, Para, Plain

RIGHT_TAB = Inches(6.9)
_EPOCH = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)


def _pin_properties(document: DocumentType) -> None:
    """Fixed timestamps, so the same truth always renders to the same bytes."""
    props = document.core_properties
    props.created = props.modified = props.last_printed = _EPOCH
    props.author = props.last_modified_by = "synthetic"


class _Sink:
    """Writes blocks into a document body or a table cell."""

    def __init__(self, target: DocumentType | _Cell, styled: bool, size: float) -> None:
        self.target, self.styled, self.size = target, styled, size
        self._fresh = isinstance(target, _Cell)  # a new cell already holds one empty paragraph

    def _paragraph(self, style: str | None = None) -> Paragraph:
        if self._fresh and isinstance(self.target, _Cell):
            self._fresh = False
            paragraph: Paragraph = self.target.paragraphs[0]
            if style:
                paragraph.style = style
            return paragraph
        added: Paragraph = self.target.add_paragraph(style=style)
        return added

    def _run(
        self,
        paragraph: Paragraph,
        text: str,
        *,
        bold: bool = False,
        italic: bool = False,
        size: float | None = None,
    ) -> None:
        run = paragraph.add_run(text)
        run.bold, run.italic = bold, italic
        run.font.size = Pt(size or self.size)

    def emit(self, block: Block) -> None:
        if isinstance(block, Heading):
            if self.styled:
                p = self._paragraph("Heading 1")
                self._run(p, block.text)
            else:
                p = self._paragraph()
                p.paragraph_format.space_before = Pt(8)
                self._run(p, block.text.upper(), bold=True, size=self.size + 1)
        elif isinstance(block, Entry):
            for line in block.lines:
                p = self._paragraph()
                p.paragraph_format.space_after = Pt(0)
                weight = line.weight
                self._run(p, line.left, bold=weight == "bold", italic=weight == "italic")
                if line.right:
                    p.paragraph_format.tab_stops.add_tab_stop(RIGHT_TAB, WD_TAB_ALIGNMENT.RIGHT)
                    self._run(p, "\t" + line.right, italic=weight == "bold")
        elif isinstance(block, Bullet):
            self._run(self._paragraph("List Bullet"), block.text)
        elif isinstance(block, Para | Plain):
            self._run(self._paragraph(), block.text)


def _header(sink: _Sink, composed: Composed, sep: str, styled: bool) -> None:
    name = sink._paragraph("Title" if styled else None)
    sink._run(name, composed.contact.name, bold=True, size=sink.size + 9)
    items = list(composed.contact.items)
    items += [url for _, url in composed.contact.labelled_links]
    p = sink._paragraph()
    sink._run(p, sep.join(items))


def render_flow(composed: Composed, sep: str, *, styled: bool, size: float = 10.5) -> bytes:
    document = Document()
    for section in document.sections:
        section.left_margin = section.right_margin = Inches(0.8)
    sink = _Sink(document, styled, size)
    _header(sink, composed, sep, styled)
    for blocks in composed.sections.values():
        for block in blocks:
            sink.emit(block)
    buffer = io.BytesIO()
    _pin_properties(document)
    document.save(buffer)
    return buffer.getvalue()


def render_table_sidebar(composed: Composed, *, size: float = 10.0) -> bytes:
    """A one-row, two-cell table: sidebar on the left, main column on the right."""
    document = Document()
    for section in document.sections:
        section.left_margin = section.right_margin = Inches(0.6)
    table = document.add_table(rows=1, cols=2)
    left, right = table.rows[0].cells
    left.width, right.width = Inches(2.2), Inches(5.0)
    side, main = _Sink(left, False, size), _Sink(right, False, size)
    p = main._paragraph()
    main._run(p, composed.contact.name, bold=True, size=size + 10)
    side.emit(Heading("Contact"))
    for item in [*composed.contact.items, *(u for _, u in composed.contact.labelled_links)]:
        side.emit(Plain(item))
    for key in ("skills", "education", "certifications"):
        for block in composed.sections.get(key, []):
            side.emit(Plain(block.text) if isinstance(block, Bullet) else block)
    for key in ("summary", "experience", "projects"):
        for block in composed.sections.get(key, []):
            main.emit(block)
    buffer = io.BytesIO()
    _pin_properties(document)
    document.save(buffer)
    return buffer.getvalue()
