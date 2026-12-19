"""JSON-ready dictionaries from the output schema.

Written by hand instead of ``dataclasses.asdict`` for two reasons: the output
order is fixed (so two runs are byte-identical) and ``Evidence`` is rendered
compactly, with the end of the range omitted when it is the same line.
"""

from __future__ import annotations

import dataclasses
import json
from typing import Any

from .schema import Evidence, Resume


def _evidence(e: Evidence) -> dict[str, Any]:
    out: dict[str, Any] = {"page": e.page, "line": e.line}
    if (e.end_page, e.end_line) != (e.page, e.line):
        out["end_page"], out["end_line"] = e.end_page, e.end_line
    out["text"] = e.text
    if e.match is not None:
        out["match"] = e.match
    return out


def to_jsonable(obj: Any) -> Any:
    if isinstance(obj, Evidence):
        return _evidence(obj)
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: to_jsonable(getattr(obj, f.name)) for f in dataclasses.fields(obj)}
    if isinstance(obj, tuple | list):
        return [to_jsonable(x) for x in obj]
    return obj


def to_json(resume: Resume, *, indent: int | None = 2) -> str:
    return json.dumps(to_jsonable(resume), ensure_ascii=False, indent=indent)
