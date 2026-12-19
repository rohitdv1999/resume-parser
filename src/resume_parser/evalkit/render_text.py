"""Plain-text writer: hard-wrapped, with the habits of people who write résumés in an editor."""

from __future__ import annotations

import textwrap

from .blocks import Block, Bullet, Composed, Entry, Heading, Para, Plain

WIDTH = 78


def render_text(composed: Composed, *, marker: str, underline: bool, indent_entries: bool) -> bytes:
    out: list[str] = [
        composed.contact.name.upper(),
        " | ".join([*composed.contact.items, *(u for _, u in composed.contact.labelled_links)]),
        "",
    ]
    for blocks in composed.sections.values():
        for block in blocks:
            out += _emit(block, marker, underline, indent_entries)
        out.append("")
    return "\n".join(out).encode("utf-8")


def _emit(block: Block, marker: str, underline: bool, indent: bool) -> list[str]:
    if isinstance(block, Heading):
        lines = [block.text.upper()]
        if underline:
            lines.append("-" * len(block.text))
        return lines
    if isinstance(block, Entry):
        lines = []
        for line in block.lines:
            pad = "  " if indent else ""
            if line.right:
                gap = max(3, WIDTH - len(pad) - len(line.left) - len(line.right))
                lines.append(f"{pad}{line.left}{' ' * gap}{line.right}")
            else:
                lines.append(pad + line.left)
        return lines
    if isinstance(block, Bullet):
        return textwrap.wrap(
            block.text,
            WIDTH,
            initial_indent=f"{marker} ",
            subsequent_indent=" " * (len(marker) + 1),
            break_on_hyphens=False,
        )
    if isinstance(block, Para | Plain):
        return textwrap.wrap(block.text, WIDTH, break_on_hyphens=False)
    return []
