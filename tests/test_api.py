from __future__ import annotations

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("multipart")

from fastapi.testclient import TestClient

from conftest import RESUME_TEXT
from resume_parser import api
from resume_parser.limits import Limits

client = TestClient(api.app)


def post(name: str, data: bytes):  # type: ignore[no-untyped-def]
    return client.post("/parse", files={"file": (name, data, "application/octet-stream")})


def test_parse_ok() -> None:
    response = post("dana.txt", RESUME_TEXT.encode())
    assert response.status_code == 200
    assert response.json()["contact"]["name"]["value"] == "Dana Whitfield"


def test_wrong_type_is_415() -> None:
    response = post("dana.png", b"\x89PNG....")
    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "unsupported_format"


def test_oversize_is_413_before_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "LIMITS", Limits(max_bytes=1000))
    response = post("dana.txt", b"x" * 5000)
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"


def test_unparseable_file_has_a_code_not_a_trace() -> None:
    response = post("bad.pdf", b"%PDF-1.7 nonsense")
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "malformed_file"


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok"}
