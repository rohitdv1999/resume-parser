"""PDF writers built on reportlab's canvas.

A tiny flow engine instead of reportlab's platypus, because the corpus needs
things platypus hides: exact column geometry, a symbol-font bullet, hyphenation
at a line end, hyperlink annotations and a running header and footer.
"""

from __future__ import annotations

import io
from collections.abc import Callable
from dataclasses import dataclass

from reportlab.lib.pagesizes import letter
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from .blocks import Block, Bullet, Composed, Contact, Entry, EntryLine, Heading, Para, Plain

PAGE_W, PAGE_H = letter
FONTS = {
    "Helvetica": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique"),
    "Times": ("Times-Roman", "Times-Bold", "Times-Italic"),
}


@dataclass(frozen=True, slots=True)
class PdfStyle:
    family: str = "Helvetica"
    size: float = 10.5
    heading: str = "caps_rule"  # caps_rule | title_bold | caps_plain
    bullet: str = "dot"  # dot | dash | square | disc
    hyphenate: bool = False
    leading: float = 1.25
    furniture: bool = False


class LayoutOverflow(Exception):
    """A column layout that was asked to run onto a second page."""


class Writer:
    def __init__(self, style: PdfStyle, name: str, *, single_page: bool = False) -> None:
        self.buffer = io.BytesIO()
        self.canvas = Canvas(self.buffer, pagesize=letter, pageCompression=0, invariant=1)
        self.style = style
        self.name = name
        self.page = 1
        self.regions: list[Region] = []
        self.single_page = single_page
        self.decorate: Callable[[Canvas], None] | None = None
        self._furnish()

    def font(self, weight: str) -> str:
        regular, bold, italic = FONTS[self.style.family]
        return {"plain": regular, "bold": bold, "italic": italic}[weight]

    def _furnish(self) -> None:
        if self.decorate:
            self.decorate(self.canvas)
        if self.style.furniture:
            self.canvas.setFont(FONTS[self.style.family][0], 8)
            self.canvas.drawCentredString(PAGE_W / 2, 28, f"{self.name} | Page {self.page}")
            if self.page > 1:
                self.canvas.drawString(54, PAGE_H - 34, self.name)

    def new_page(self) -> None:
        if self.single_page:
            raise LayoutOverflow
        self.canvas.showPage()
        self.page += 1
        for region in self.regions:
            region.y = region.top
        self._furnish()

    def finish(self) -> bytes:
        self.canvas.save()
        return self.buffer.getvalue()


class Region:
    """A rectangle of the page that content flows down."""

    def __init__(
        self,
        writer: Writer,
        x0: float,
        x1: float,
        top: float = 54,
        bottom: float = 54,
        *,
        stack_dates: bool = False,
    ) -> None:
        self.w, self.x0, self.x1 = writer, x0, x1
        self.stack_dates = stack_dates
        self.top, self.bottom = top, bottom
        self.y = top
        writer.regions.append(self)

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    def _need(self, height: float) -> None:
        if self.y + height > PAGE_H - self.bottom:
            self.w.new_page()

    def _draw(self, x: float, text: str, weight: str, size: float, *, right: bool = False) -> None:
        c = self.w.canvas
        c.setFont(self.w.font(weight), size)
        baseline = PAGE_H - (self.y + size)
        (c.drawRightString if right else c.drawString)(x, baseline, text)

    def wrap(
        self, text: str, weight: str, size: float, width: float, first: float | None = None
    ) -> list[str]:
        font = self.w.font(weight)
        lines: list[str] = []
        current = ""
        limit = first if first is not None else width
        for word in text.split():
            trial = f"{current} {word}".strip()
            if stringWidth(trial, font, size) <= limit:
                current = trial
                continue
            if self.w.style.hyphenate and len(word) >= 9:
                room = limit - stringWidth(current + " ", font, size) if current else 0
                for cut in range(len(word) - 3, 3, -1):
                    if stringWidth(word[:cut] + "-", font, size) <= room:
                        lines.append(f"{current} {word[:cut]}-".strip())
                        current, limit = word[cut:], width
                        break
                else:
                    lines.append(current)
                    current, limit = word, width
                continue
            lines.append(current)
            current, limit = word, width
        if current:
            lines.append(current)
        return lines

    def space(self, points: float) -> None:
        self.y += points

    def emit(self, block: Block) -> None:
        style = self.w.style
        size = style.size
        step = size * style.leading
        if isinstance(block, Heading):
            self._need(step * 3)
            self.y += 7
            text = block.text if style.heading == "title_bold" else block.text.upper()
            weight = "plain" if style.heading == "caps_plain" else "bold"
            self._draw(self.x0, text, weight, size + (2 if style.heading == "title_bold" else 1))
            self.y += step + 1
            if style.heading == "caps_rule":
                self.w.canvas.line(self.x0, PAGE_H - self.y, self.x1, PAGE_H - self.y)
                self.y += 3
        elif isinstance(block, Entry):
            self.y += 3
            for line in block.lines:
                self._entry_line(line, step, size)
        elif isinstance(block, Bullet):
            self._bullet(block.text, step, size)
        elif isinstance(block, Para | Plain):
            for text in self.wrap(block.text, "plain", size, self.width):
                self._need(step)
                self._draw(self.x0, text, "plain", size)
                self.y += step

    def _entry_line(self, line: EntryLine, step: float, size: float) -> None:
        if self.stack_dates and line.right:
            self._entry_line(EntryLine(line.left, None, line.weight), step, size)
            self._entry_line(EntryLine(line.right, None, "italic"), step, size)
            return
        font = self.w.font(line.weight)
        right_width = stringWidth(line.right, font, size) + 14 if line.right else 0
        pieces = self.wrap(line.left, line.weight, size, self.width, self.width - right_width)
        for index, piece in enumerate(pieces):
            self._need(step)
            self._draw(self.x0, piece, line.weight, size)
            if index == 0 and line.right:
                self._draw(
                    self.x1,
                    line.right,
                    "italic" if line.weight == "bold" else line.weight,
                    size,
                    right=True,
                )
            self.y += step

    def _bullet(self, text: str, step: float, size: float) -> None:
        indent = 14.0
        pieces = self.wrap(text, "plain", size, self.width - indent)
        self._need(step * min(len(pieces), 2))
        c = self.w.canvas
        kind = self.w.style.bullet
        baseline = PAGE_H - (self.y + size)
        if kind == "dot":
            c.setFont(self.w.font("plain"), size)
            c.drawString(self.x0 + 3, baseline, "\u2022")
        elif kind == "dash":
            c.setFont(self.w.font("plain"), size)
            c.drawString(self.x0 + 3, baseline, "-")
        else:
            c.setFont("ZapfDingbats", size * 0.6)
            c.drawString(self.x0 + 3, baseline + 1, "n" if kind == "square" else "l")
        for piece in pieces:
            self._need(step)
            self._draw(self.x0 + indent, piece, "plain", size)
            self.y += step
        self.y += 1.5


def _contact_lines(region: Region, contact: Contact, sep: str) -> list[str]:
    size = region.w.style.size
    font = region.w.font("plain")
    lines: list[str] = []
    current = ""
    for item in contact.items:
        trial = f"{current}{sep}{item}" if current else item
        if stringWidth(trial, font, size) > region.width and current:
            lines.append(current)
            current = item
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def _link_label(region: Region, contact: Contact, step: float) -> None:
    """Draw ``LinkedIn``-style labels whose URL lives only in the annotation."""
    size = region.w.style.size
    x = region.x0
    for label, url in contact.labelled_links:
        region._draw(x, label, "plain", size)
        width = stringWidth(label, region.w.font("plain"), size)
        region.w.canvas.linkURL(url, (x, PAGE_H - region.y - step, x + width, PAGE_H - region.y), relative=0)
        x += width + 14


def render_single_column(composed: Composed, style: PdfStyle, sep: str, center: bool) -> bytes:
    w = Writer(style, composed.contact.name)
    region = Region(w, 54, PAGE_W - 54, top=54, bottom=58)
    size = style.size
    c = w.canvas
    c.setFont(w.font("bold"), size + 9)
    name_y = PAGE_H - (region.y + size + 9)
    (
        c.drawCentredString(PAGE_W / 2, name_y, composed.contact.name)
        if center
        else c.drawString(region.x0, name_y, composed.contact.name)
    )
    region.y += (size + 9) * 1.3
    for line in _contact_lines(region, composed.contact, sep):
        region._draw(
            PAGE_W / 2 - stringWidth(line, w.font("plain"), size) / 2 if center else region.x0,
            line,
            "plain",
            size,
        )
        region.y += size * 1.3
    if composed.contact.labelled_links:
        _link_label(region, composed.contact, size * 1.3)
        region.y += size * 1.3
    for blocks in composed.sections.values():
        for block in blocks:
            region.emit(block)
    return w.finish()


def render_sidebar(composed: Composed, style: PdfStyle) -> bytes:
    w = Writer(style, composed.contact.name, single_page=True)
    split = 235.0

    def decorate(canvas: Canvas) -> None:
        canvas.setFillGray(0.93)
        canvas.rect(0, 0, split, PAGE_H, stroke=0, fill=1)
        canvas.setFillGray(0)

    w.decorate = decorate
    decorate(w.canvas)
    side = Region(w, 24, split - 16, top=48, bottom=40, stack_dates=True)
    main = Region(w, split + 24, PAGE_W - 40, top=48, bottom=50)
    size = style.size
    main.w.canvas.setFont(w.font("bold"), size + 11)
    main.w.canvas.drawString(main.x0, PAGE_H - (main.y + size + 11), composed.contact.name)
    main.y += (size + 11) * 1.5
    side.emit(Heading("Contact"))
    for item in composed.contact.items:
        for text in side.wrap(item, "plain", size - 0.5, side.width):
            side._draw(side.x0, text, "plain", size - 0.5)
            side.y += size * 1.3
    if composed.contact.labelled_links:
        _link_label(side, composed.contact, size * 1.3)
        side.y += size * 1.3
    for key in ("skills", "education", "certifications"):
        for block in composed.sections.get(key, []):
            side.emit(block)
    for key in ("summary", "experience", "projects"):
        for block in composed.sections.get(key, []):
            main.emit(block)
    return w.finish()


def render_two_column(composed: Composed, style: PdfStyle, sep: str) -> bytes:
    w = Writer(style, composed.contact.name, single_page=True)
    full = Region(w, 54, PAGE_W - 54, top=48, bottom=50)
    size = style.size
    c = w.canvas
    c.setFont(w.font("bold"), size + 9)
    c.drawString(full.x0, PAGE_H - (full.y + size + 9), composed.contact.name)
    full.y += (size + 9) * 1.3
    for line in _contact_lines(full, composed.contact, sep):
        full._draw(full.x0, line, "plain", size)
        full.y += size * 1.3
    if composed.contact.labelled_links:
        _link_label(full, composed.contact, size * 1.3)
        full.y += size * 1.3
    start = full.y + 6
    left = Region(w, 54, 54 + 270, top=start, bottom=50)
    right = Region(w, 54 + 270 + 26, PAGE_W - 54, top=start, bottom=50, stack_dates=True)
    for key in ("summary", "experience", "projects"):
        for block in composed.sections.get(key, []):
            left.emit(block)
    for key in ("skills", "education", "certifications"):
        for block in composed.sections.get(key, []):
            right.emit(block)
    return w.finish()
