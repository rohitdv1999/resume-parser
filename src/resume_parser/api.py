"""A small HTTP endpoint. Optional: ``pip install 'resume-parser[api]'``.

    uvicorn resume_parser.api:app

The endpoint accepts one file per request and enforces the same limits as the
library, plus a cap on the request body that is checked while it streams so an
oversized upload is refused without being read into memory first.
"""

from __future__ import annotations

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from .errors import ResumeParserError, ScannedDocument, UnsupportedFormat
from .limits import Limits
from .parser import ParseOptions, parse_bytes
from .serialize import to_jsonable

ALLOWED_SUFFIXES = (".pdf", ".docx", ".txt")
_CHUNK = 64 * 1024
_STATUS = {
    "unsupported_format": 415,
    "file_too_large": 413,
    "empty_file": 422,
    "scanned_document": 422,
    "encrypted_file": 422,
    "malformed_file": 422,
    "too_many_pages": 422,
    "too_complex": 422,
    "parse_timeout": 504,
}

LIMITS = Limits()
app = FastAPI(title="resume-parser", version="0.1.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


async def _read_capped(upload: UploadFile, cap: int) -> bytes:
    chunks: list[bytes] = []
    size = 0
    while chunk := await upload.read(_CHUNK):
        size += len(chunk)
        if size > cap:
            raise HTTPException(
                413, {"code": "file_too_large", "message": f"file is larger than {cap} bytes"}
            )
        chunks.append(chunk)
    return b"".join(chunks)


@app.post("/parse")
async def parse(file: UploadFile = File(...)) -> JSONResponse:  # noqa: B008
    name = file.filename or ""
    if not name.lower().endswith(ALLOWED_SUFFIXES):
        raise HTTPException(
            415, {"code": UnsupportedFormat.code, "message": "send a .pdf, .docx or .txt file"}
        )
    data = await _read_capped(file, LIMITS.max_bytes)
    try:
        resume = parse_bytes(data, name, limits=LIMITS, options=ParseOptions())
    except ResumeParserError as exc:
        detail: dict[str, object] = {"code": exc.code, "message": exc.message}
        if isinstance(exc, ScannedDocument):
            detail["pages"] = exc.pages
        raise HTTPException(_STATUS.get(exc.code, 422), detail) from exc
    return JSONResponse(to_jsonable(resume))
