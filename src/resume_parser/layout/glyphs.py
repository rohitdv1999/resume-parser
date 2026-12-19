"""Glyph repair: ligatures, odd bullets, invisible characters, hyphenation.

PDF text layers are full of encoding accidents. A ligature glyph arrives as one
code point ("ﬁ"), a bullet drawn from a symbol font arrives as ``(cid:127)`` or a
private-use character, and a soft hyphen hides inside a word. None of these is
content; all of them break matching later ("ﬁnance" is not "finance"). They are
repaired here, once, so no later stage has to know they exist.
"""

from __future__ import annotations

import re
import unicodedata

_INVISIBLE = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\u2060\ufeff"))
_CID = re.compile(r"\(cid:\d+\)")
_SPACES = re.compile(r"[ \u00a0\u2000-\u200a\u202f\u205f\u3000]+")

# Characters a bullet is drawn with. Dingbat and symbol fonts are handled by the
# caller via font names (the glyph code is meaningless there), but the commonly
# remapped ones are listed so plain-text and DOCX input is covered too.
_BULLET_CHARS = frozenset("•·●○◦▪▫■□◆◇►▶▸‣⁃∙➢➤➔❖✓✔✦★☆※")
_DASH_BULLETS = frozenset("-–—−")
_MARKER = re.compile(r"^\s*(?:\(cid:\d+\)|[\ue000-\uf8ff]|[*]|" + "[" + "".join(_BULLET_CHARS) + r"])\s*")
_DASH_MARKER = re.compile(r"^\s*[-–—−]\s+(?=\S)")

# A hyphen that ends a wrapped line is usually line-break hyphenation, but in
# these compounds the hyphen is part of the word and must survive the join.
_KEEP_HYPHEN = frozenset(
    {
        "cross",
        "full",
        "end",
        "front",
        "back",
        "high",
        "low",
        "multi",
        "self",
        "real",
        "cloud",
        "open",
        "non",
        "well",
        "data",
        "client",
        "server",
        "user",
        "machine",
        "state",
        "large",
        "long",
        "short",
        "hands",
        "first",
        "third",
        "time",
        "cost",
        "peer",
        "day",
        "year",
    }
)
_TRAILING_WORD = re.compile(r"[^\W\d_]+$")


def normalize_text(raw: str) -> str:
    """Repair one line of extracted text. Tabs are kept: they mark layout gaps."""
    text = unicodedata.normalize("NFKC", raw).translate(_INVISIBLE)
    text = _CID.sub("", text)
    text = "".join(ch for ch in text if ch == "\t" or unicodedata.category(ch) != "Cc")
    text = _SPACES.sub(" ", text)
    text = re.sub(r" ?\t ?", "\t", text)
    return text.strip()


def split_marker(raw: str, *, symbolic_first: bool = False) -> tuple[bool, str]:
    """Split a leading bullet marker off ``raw``.

    Returns ``(is_bullet, remainder)``. ``symbolic_first`` is set by the PDF
    extractor when the first word is drawn from a symbol or dingbat font: the
    glyph code in such fonts is arbitrary (a square arrives as the letter "n"),
    so the font, not the character, is the evidence.
    """
    if symbolic_first:
        parts = raw.lstrip().split(None, 1)
        if parts and len(parts[0]) <= 2:
            return True, parts[1] if len(parts) > 1 else ""
    match = _MARKER.match(raw)
    if match:
        return True, raw[match.end() :]
    match = _DASH_MARKER.match(raw)
    if match:
        return True, raw[match.end() :]
    return False, raw


def join_wrapped(previous: str, following: str) -> str:
    """Join two physical lines of one paragraph.

    A trailing hyphen followed by a lowercase continuation is line-break
    hyphenation and is removed ("develop-" + "ment" -> "development") unless the
    stem is a short fragment or a known compound prefix ("e-" + "commerce",
    "full-" + "stack"), where the hyphen belongs to the word.
    """
    previous = previous.rstrip()
    following = following.lstrip()
    if not previous:
        return following
    if not following:
        return previous
    if previous.endswith("-") and len(previous) >= 3 and previous[-2].isalpha():
        if following[0].islower():
            stem = _TRAILING_WORD.search(previous[:-1])
            word = stem.group().lower() if stem else ""
            if len(word) <= 2 or word in _KEEP_HYPHEN:
                return previous + following
            return previous[:-1] + following
        return previous + following
    return f"{previous} {following}"
