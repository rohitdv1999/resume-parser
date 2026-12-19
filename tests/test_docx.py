from __future__ import annotations

import io

from docx import Document

from resume_parser import parse_bytes


def build(fill) -> bytes:  # type: ignore[no-untyped-def]
    document = Document()
    fill(document)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_headings_bullets_and_hyperlink_style_paragraphs() -> None:
    def fill(d):  # type: ignore[no-untyped-def]
        d.add_heading("Dana Whitfield", 0)
        d.add_paragraph("dana@example.com | Austin, TX")
        d.add_heading("Experience", 1)
        d.add_paragraph("Senior Engineer, Northwind Systems\tMar 2021 - Present")
        d.add_paragraph("Built the billing pipeline", style="List Bullet")

    resume = parse_bytes(build(fill), "r.docx")
    assert resume.source.kind == "docx"
    assert resume.experience[0].bullets[0].value == "Built the billing pipeline"
    assert resume.experience[0].dates is not None


def test_table_layout_is_read_row_by_row() -> None:
    def fill(d):  # type: ignore[no-untyped-def]
        d.add_paragraph("Dana Whitfield")
        d.add_heading("Experience", 1)
        table = d.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "Senior Engineer, Northwind Systems"
        table.cell(0, 1).text = "Mar 2021 - Present"
        table.cell(1, 0).text = "Software Engineer, Harbor Analytics"
        table.cell(1, 1).text = "Jun 2018 - Feb 2021"

    resume = parse_bytes(build(fill), "r.docx")
    assert len(resume.experience) == 2
    assert resume.experience[1].dates is not None
    assert resume.experience[1].dates.value.start == "2018-06"


def test_sidebar_table_cells_stay_in_their_own_column() -> None:
    def fill(d):  # type: ignore[no-untyped-def]
        table = d.add_table(rows=1, cols=2)
        left, right = table.rows[0].cells
        left.text = "SKILLS"
        left.add_paragraph("Python")
        left.add_paragraph("Go")
        right.text = "Dana Whitfield"
        right.add_paragraph("EXPERIENCE")
        right.add_paragraph("Senior Engineer, Northwind Systems  Mar 2021 - Present")
        right.add_paragraph("Built the billing pipeline")

    resume = parse_bytes(build(fill), "r.docx")
    assert resume.contact.name is not None
    assert resume.contact.name.value == "Dana Whitfield"
    assert {f.value.name for f in resume.skills} >= {"Python", "Go"}
    assert resume.experience and resume.experience[0].company is not None
    assert resume.experience[0].company.value == "Northwind Systems"


def test_text_box_paragraphs_stay_together_as_one_column() -> None:
    from docx.oxml import parse_xml

    box = (
        '<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape"><w:pict><wps:wsp>'
        "<wps:txbx><w:txbxContent>"
        "<w:p><w:r><w:t>SKILLS</w:t></w:r></w:p><w:p><w:r><w:t>Python, Go</w:t></w:r></w:p>"
        "</w:txbxContent></wps:txbx></wps:wsp></w:pict></w:r>"
    )

    def fill(d):  # type: ignore[no-untyped-def]
        d.add_paragraph("Dana Whitfield")
        d.add_paragraph("body")._p.append(parse_xml(box))

    resume = parse_bytes(build(fill), "r.docx")
    assert {f.value.name for f in resume.skills} == {"Python", "Go"}
