"""DOCX résumés.

python-docx exposes paragraphs and tables separately, but a résumé's reading
order interleaves them, and many templates build their sidebar from a table or a
text box. The body is therefore walked in document order:

* a table row whose cells each hold one short paragraph is one line, cells
  joined by tabs (a "Company <TAB> Dates" row);
* any other table cell is read as a column of its own, left cell first;
* paragraphs inside text boxes are read as a column, and ignored duplicates in
  ``mc:Fallback`` are skipped so a box is not read twice.

Content python-docx cannot see (headers, footers) is page furniture by
definition; content it cannot reach (nested tables) is reported as a notice
rather than dropped silently.
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Iterator
from typing import Any

import docx
from docx.document import Document as DocxDocument
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from ..errors import EmptyFile, MalformedFile, TooComplex
from ..layout.glyphs import normalize_text, split_marker
from ..limits import Deadline, Limits
from ..model import Document, Line, LinkAnnotation, PageInfo, SourceKind

_LINE_UNIT = 12.0
_HEADING_STYLES = ("heading", "title")


def _guard_archive(data: bytes, limits: Limits) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            expanded = sum(info.file_size for info in archive.infolist())
    except zipfile.BadZipFile as exc:
        raise MalformedFile("not a valid DOCX archive") from exc
    if expanded > limits.max_docx_expanded_bytes:
        raise TooComplex(f"DOCX expands to {expanded} bytes (limit {limits.max_docx_expanded_bytes})")


def _is_bullet(paragraph: Paragraph) -> bool:
    properties = paragraph._p.pPr
    if properties is not None and properties.numPr is not None:
        return True
    name = (paragraph.style.name if paragraph.style is not None else "") or ""
    return name.lower().startswith("list")


def _style_flags(paragraph: Paragraph) -> tuple[float | None, bool, bool]:
    """Font size in points, bold, heading style."""
    sizes = [r.font.size.pt for r in paragraph.runs if r.text.strip() and r.font.size is not None]
    style = paragraph.style
    if not sizes and style is not None and style.font is not None and style.font.size is not None:
        sizes = [style.font.size.pt]
    runs = [r for r in paragraph.runs if r.text.strip()]
    style_bold = bool(style is not None and style.font is not None and style.font.bold)
    bold = bool(runs) and all(r.bold or (r.bold is None and style_bold) for r in runs)
    name = ((style.name if style is not None else "") or "").lower()
    heading = name.startswith(_HEADING_STYLES)
    return (max(sizes) if sizes else None), bold, heading


def _walk(document: DocxDocument) -> Iterator[Paragraph | Table]:
    body = document.element.body
    for child in body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, document)
        elif child.tag == qn("w:tbl"):
            yield Table(child, document)


def _text_boxes(paragraph: Paragraph) -> list[list[Paragraph]]:
    """The paragraphs of each text box anchored in ``paragraph``, one list per box.

    Word writes a text box twice (DrawingML plus a VML fallback); the fallback is skipped.
    """
    boxes: list[list[Paragraph]] = []
    for box in paragraph._p.iter(qn("w:txbxContent")):
        if any(a.tag.endswith("}Fallback") for a in box.iterancestors()):
            continue
        boxes.append([Paragraph(p, paragraph._parent) for p in box.iter(qn("w:p"))])
    return boxes


class _Builder:
    def __init__(self, deadline: Deadline, limits: Limits) -> None:
        self.lines: list[Line] = []
        self.links: list[LinkAnnotation] = []
        self.boxes = 0
        self.notices: list[tuple[str, str]] = []
        self._deadline = deadline
        self._limits = limits
        self._gap = 0.0

    def add(self, text: str, paragraph: Paragraph | None, column: str) -> None:
        for part in text.split("\n"):
            raw = part.strip()
            if not raw:
                continue
            if len(self.lines) >= self._limits.max_lines:
                raise TooComplex(f"more than {self._limits.max_lines} lines")
            size = bold = heading = None
            list_item = False
            indent = 0.0
            if paragraph is not None:
                size, bold, heading = _style_flags(paragraph)
                list_item = _is_bullet(paragraph)
                left = paragraph.paragraph_format.left_indent
                indent = left.pt if left is not None else 0.0
                before = paragraph.paragraph_format.space_before
                self._gap = before.pt if before is not None else self._gap
            marked, rest = split_marker(raw)
            bullet = list_item or marked
            number = len(self.lines) + 1
            self.lines.append(
                Line(
                    page=1,
                    number=number,
                    raw=raw,
                    text=normalize_text(rest),
                    bullet=bullet,
                    x0=indent,
                    x1=indent + len(raw),
                    top=float(number),
                    bottom=float(number) + 1.0,
                    size=size,
                    bold=bool(bold),
                    gap_before=self._gap,
                    heading_style=bool(heading),
                    column=column,
                )
            )
            self._gap = 0.0
        if paragraph is not None:
            self._collect_links(paragraph)

    def _collect_links(self, paragraph: Paragraph) -> None:
        if not self.lines:
            return
        try:
            hyperlinks = paragraph.hyperlinks
        except AttributeError:  # pragma: no cover - python-docx < 1.0
            return
        for link in hyperlinks:
            if link.url:
                self.links.append(LinkAnnotation(1, link.url, 0.0, 0.0, 0.0, 0.0, line=self.lines[-1].number))

    def paragraph(self, paragraph: Paragraph, column: str) -> None:
        self._deadline.check("docx")
        text = paragraph.text
        if text.strip():
            self.add(text, paragraph, column)
        for box in _text_boxes(paragraph):
            self.boxes += 1
            for boxed in box:
                if boxed.text.strip():
                    self.add(boxed.text, boxed, f"{column}x{self.boxes}")

    def table(self, table: Table, index: int) -> None:
        for row in table.rows:
            cells: list[Any] = []
            seen: set[int] = set()
            for cell in row.cells:
                if id(cell._tc) not in seen:
                    seen.add(id(cell._tc))
                    cells.append(cell)
            filled = [[p for p in c.paragraphs if p.text.strip()] for c in cells]
            if len(cells) > 1 and all(len(f) <= 1 for f in filled) and any(filled):
                tabbed = "\t".join(f[0].text.strip() if f else "" for f in filled)
                lead = next(f[0] for f in filled if f)
                self.add(tabbed, lead, f"t{index}")
                continue
            for cell_index, paragraphs in enumerate(filled):
                for paragraph in paragraphs:
                    self.paragraph(paragraph, f"t{index}.{cell_index}")
            if any(cell.tables for cell in cells):
                self.notices.append(("docx_nested_table_skipped", "a nested table was not read"))


def extract_docx(data: bytes, limits: Limits, deadline: Deadline) -> Document:
    _guard_archive(data, limits)
    try:
        document = docx.Document(io.BytesIO(data))
    except (KeyError, ValueError, zipfile.BadZipFile) as exc:
        raise MalformedFile(f"not a readable DOCX file: {type(exc).__name__}") from exc
    except Exception as exc:  # python-docx raises PackageNotFoundError and lxml errors
        raise MalformedFile(f"not a readable DOCX file: {type(exc).__name__}") from exc

    builder = _Builder(deadline, limits)
    table_index = 0
    for block in _walk(document):
        if isinstance(block, Paragraph):
            builder.paragraph(block, "")
        else:
            builder.table(block, table_index)
            table_index += 1
    if not builder.lines:
        raise EmptyFile("the DOCX has no text in its body")
    result = Document(
        kind=SourceKind.DOCX,
        pages=(PageInfo(1, 0.0, 0.0),),
        lines=builder.lines,
        annotations=tuple(builder.links),
        notices=builder.notices,
        extractor="python-docx",
    )
    return result
