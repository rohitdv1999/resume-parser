from __future__ import annotations

import json
from pathlib import Path

import pytest

from conftest import RESUME_TEXT, make_text_pdf
from resume_parser.cli import EXIT_OK, EXIT_REFUSED, main


@pytest.fixture
def resume_file(tmp_path: Path) -> Path:
    path = tmp_path / "dana.txt"
    path.write_text(RESUME_TEXT, encoding="utf-8")
    return path


def test_json_output(resume_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(resume_file), "--as-of", "2026-06"]) == EXIT_OK
    data = json.loads(capsys.readouterr().out)
    assert data["contact"]["name"]["value"] == "Dana Whitfield"
    assert data["experience_summary"]["value"]["as_of"] == "2026-06"


def test_explain_shows_evidence(resume_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(resume_file), "--explain", "--as-of", "2026-06"]) == EXIT_OK
    out = capsys.readouterr().out
    assert "CONSERVATION" in out
    assert "Senior Engineer" in out and "p1 l" in out


def test_scanned_pdf_exits_with_a_typed_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from reportlab.pdfgen.canvas import Canvas

    path = tmp_path / "blank.pdf"
    canvas = Canvas(str(path))
    canvas.showPage()
    canvas.save()
    assert main([str(path)]) == EXIT_REFUSED
    err = json.loads(capsys.readouterr().err)
    assert err["error"]["code"] == "scanned_document"


def test_missing_file_is_a_refusal_not_a_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([str(tmp_path / "nope.pdf")]) == EXIT_REFUSED
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "unreadable"


def test_bad_as_of_is_rejected(resume_file: Path) -> None:
    with pytest.raises(SystemExit) as info:
        main([str(resume_file), "--as-of", "next tuesday"])
    assert info.value.code == 2


def test_pdf_end_to_end(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "r.pdf"
    path.write_bytes(make_text_pdf([ln for ln in RESUME_TEXT.splitlines() if ln.strip()][:14], step=13))
    assert main([str(path), "--as-of", "2026-06"]) == EXIT_OK
    assert json.loads(capsys.readouterr().out)["source"]["kind"] == "pdf"
