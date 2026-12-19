# resume-parser

A deterministic resume parser: PDF, DOCX and plain text in, structured JSON out, with the page, line and exact source text behind every field.

[![ci](https://github.com/rohitdv1999/resume-parser/actions/workflows/ci.yml/badge.svg)](https://github.com/rohitdv1999/resume-parser/actions/workflows/ci.yml)

## Why it exists

Resume parsing fails quietly. A two-column PDF is read across the gutter, so "Skills" ends up interleaved with "Experience". A sidebar's last section swallows the first lines of the main column. "Go" and "R" turn into skills in sentences about go-to-market plans and Series C rounds. A scanned PDF yields an empty result that looks the same as a candidate with no experience. Total experience is the sum of the role lengths, so two overlapping jobs count twice.

This project takes the opposite position on each of those:

- Every field carries its evidence: page, line, the exact source text, and a confidence.
- A value the parser cannot place with enough confidence is withheld and listed, not guessed.
- Every source line is accounted for: used by a field, removed as page furniture, or reported as unassigned, with a reason.
- A file it cannot read raises a typed error instead of returning an empty resume.
- The same input gives the same output. There is no clock, no randomness and no network.

It runs locally and needs no keys or models.

## Quickstart

Python 3.12 or newer.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
resume-parse examples/sidebar.pdf --explain --as-of 2026-06
```

`--as-of` says what "Present" means. Without it, "Present" is the latest date found in the file itself, and the output says so. The first lines of the real output:

```text
pdf · 1 page(s) · extractor pdfplumber · parser 0.1.0

CONTACT
  name         Ravi Santoro  [0.90, p1 l32]  "Ravi Santoro"
  email        ravi.santoro@example.com  [0.98, p1 l4]  "ravi.santoro@example.com"
  phone        512-555-0159  [0.90, p1 l5]  "512-555-0159"
  linkedin     linkedin.com/in/ravisantoro  [0.95, p1 l2]  "linkedin.com/in/ravisantoro"
  github       github.com/ravisantoro  [0.95, p1 l6]  "github.com/ravisantoro"
  location     Nashville, TN  [0.85, p1 l3]  "Nashville, TN"

SUMMARY
  summary      Enjoys working with analysts and product managers to turn vague requests into measurable work. Focused 
...
  mentioned: FastAPI

CONSERVATION  65/65 lines used, 0 removed as page furniture, 0 unassigned (0.0% of characters)
```

The default output is JSON. This is the title and dates of one role in `examples/sidebar.pdf`, from `resume-parse examples/sidebar.pdf --as-of 2026-06`:

```json
{
  "title": {
    "value": "Machine Learning Engineer",
    "confidence": 0.9,
    "evidence": [
      {
        "page": 1,
        "line": 45,
        "text": "Machine Learning Engineer\tJul 2010 - Jul 2012",
        "match": "Machine Learning Engineer"
      }
    ]
  },
  "dates": {
    "value": {
      "start": "2010-07",
      "end": "2012-07",
      "current": false,
      "precision": "month"
    },
    "confidence": 0.95,
    "evidence": [
      {
        "page": 1,
        "line": 45,
        "text": "Machine Learning Engineer\tJul 2010 - Jul 2012",
        "match": "Jul 2010 - Jul 2012"
      }
    ]
  }
}
```

`line` is the line number after reading order is rebuilt (text files skip blank lines when counting). `text` is the source line as the file spelled it, `match` is the part of it the value came from.

A scan has no text layer, and the parser says so:

```console
$ resume-parse examples/scanned.pdf; echo "exit=$?"
{"error": {"code": "scanned_document", "message": "the PDF has no text layer (a scan); supply an OCR engine to read it"}}
exit=2
```

`examples/` also has `styled.docx` and `plain.txt`. `resume-parse eval --dump DIR` writes the whole generated corpus, with the ground truth for each file, to `DIR`.

As a library:

```python
from resume_parser import ParseOptions, parse_file
from datetime import date

resume = parse_file("examples/sidebar.pdf", options=ParseOptions(as_of=date(2026, 6, 1)))
resume.experience_summary.value.total_months  # 195
resume.conservation.unassigned  # lines the parser saw and did not use
```

## Architecture

```mermaid
flowchart LR
    F[PDF / DOCX / text] --> X[extract]
    X -->|"Document: Lines with geometry, font, column"| L[layout]
    L -->|"reading order, furniture removed, wraps joined"| S[sections]
    S --> E[entities]
    E --> T[timeline]
    T --> C[conservation]
    C --> R[Resume JSON]
    O[OCR engine, optional] -.-> X
    subgraph entities
      direction TB
      CT[contact]
      EX[experience]
      ED[education]
      SK[skills]
      MS[summary, certifications, projects]
    end
    S --> entities
    entities --> T
```

| Stage | Module | What it does |
| --- | --- | --- |
| extract | `extract/` | Format sniffing by magic bytes, word boxes with fonts for PDF, document-order walk for DOCX (tables, text boxes), text. Scanned PDFs raise `ScannedDocument`. |
| layout | `layout/` | XY-cut reading order, page furniture, bullet and hyphen joining, glyph clean-up. |
| sections | `sections.py` | Scores each line as a heading from several signals and opens one section per column. |
| entities | `contact.py`, `experience.py`, `education.py`, `skills.py`, `misc_sections.py` | Turn section bodies into typed fields. |
| timeline | `timeline.py`, `dates.py` | Date ranges to months, total experience as a union, gaps and overlaps. |
| conservation | `conservation.py` | Accounts for every source line. |

## Design decisions

**1. Reading order comes from geometry, not from the order glyphs were drawn.**
A PDF stores text in drawing order, which for a two-column layout is often row by row across both columns. The parser clusters words into rows, finds a gutter that almost no row crosses, and reads a run of consecutive rows as two columns only if both sides look like columns: dense, left-aligned, at least three rows, and not paired row for row. That last test matters because a title on the left and a right-aligned date on every row also leaves a vertical gap, and splitting it would separate every job from its dates. Those rows stay one line joined with a tab. Trade-off: a genuinely two-column page with fewer than three rows per side, or with rows that line up exactly, is read as a table.

**2. A heading is a score, not a lookup.**
"Experience" in a keyword list is not enough: "Fernhill Technologies" contains a skills-section word, and a bold name at the top of a page looks like a heading. Each line gets points for wording (exact title or a partial match), capitals, weight, size, a Word heading style and the space above it, and is a heading at 50 or more. A heading with no known wording is not believed on the first line of a column. Sections are opened per column, so a sidebar's last section cannot absorb the main column's first line. Trade-off: the weights are hand-set and tuned against the synthetic corpus and a handful of real failure cases, not learned.

**3. Dates never read the clock.**
"Present" needs a reference month. The caller can pass one (`--as-of`); otherwise it is the latest date in the document, and the result records which one was used (`argument`, `document` or `none`). Year-only ranges are ambiguous, so one convention is documented and applied: `2019-2021` is the whole years between, 24 months from January 2019, and anything resting on such a range is flagged `approximate`. Total experience is the number of distinct months covered, so overlapping roles count once, and gaps of three months or more and overlaps of two months or more are reported rather than hidden. Trade-off: with the default reference, a current job in an old resume is under-counted.

**4. Evidence and conservation are part of the output.**
Each field holds the lines it came from. The conservation report then lists every other line and why it was not used (`unparsed_section`, `no_field_matched`, `withheld_low_confidence`) along with removed furniture and the share of characters left over. Content that was read and dropped is the failure a parser hides best, and this makes it visible per file. Trade-off: the JSON is several times larger than the bare values.

**5. Blank is better than wrong.**
Fields below a confidence floor (0.5 by default) are not emitted; they are listed under `withheld` with the value and the reason. A role with no recognizable employer inherits the previous one only at a lowered confidence. Unreadable input is a typed error with a stable `code`. Trade-off: recall is lower on ambiguous layouts than a parser that always fills the field.

**6. Skills use a small taxonomy with explicit ambiguity rules.**
About 110 skills with aliases, matched on word boundaries. "Go", "R", "C", "Swift", "Excel" and "Agile" are also ordinary words, so they count only with a capital and context: inside a skills list, next to an unambiguous skill, or after a cue such as "built in". "Go-to-market", "Series C", "Excel at" and "Plan R" are tested negatives. Items in a skills section that are not in the taxonomy are kept and marked `known: false` instead of dropped. Trade-off: a skill missing from the taxonomy outside a skills list is never found.

**7. The evaluation does not share code with the parser.**
`resume-parse eval` generates resumes from seeded ground truth, renders each as PDF, DOCX or text in ten layouts, parses them, and scores the output against the truth. Total experience is checked against a separately written definition (a set of months), not against the parser's own arithmetic. The committed floors in `src/resume_parser/evalkit/thresholds.json` make the command exit non-zero when the parser gets worse. Trade-off: one author wrote the generator and the parser, so the corpus contains the failures the author thought of. See Limits.

## Evaluation

```console
$ resume-parse eval
Synthetic corpus: 60 resumes, seeds 1000..1059, 10 layouts. Numbers describe this corpus only.

field                       truth   pred  precision   recall
certifications.issuer          40     40      1.000    1.000
certifications.name            77     77      1.000    1.000
contact.email                  60     60      1.000    1.000
contact.links                 120    120      1.000    1.000
contact.location               60     60      1.000    1.000
contact.name                   60     60      1.000    1.000
contact.phone                  60     60      1.000    1.000
education.dates                82     82      0.976    0.976
education.degree               82     82      0.976    0.976
education.field_of_study       76     76      0.974    0.974
education.gpa                  24     24      1.000    1.000
education.institution          82     82      0.976    0.976
experience.bullets            635    635      0.987    0.987
experience.company            222    220      1.000    0.991
experience.dates              222    220      1.000    0.991
experience.entries            222    220      1.000    0.991
experience.location           148    149      0.980    0.986
experience.title              222    220      1.000    0.991
projects.name                  49     48      1.000    0.980
projects.technologies          98     96      1.000    0.980
sections                      317    317      1.000    1.000
skills.listed                 742    743      0.999    1.000
skills.mentioned               88     90      0.978    1.000
summary                        60     60      1.000    1.000
timeline.gaps                  26     28      0.929    1.000
timeline.overlaps              12     11      1.000    0.917

content loss (truth text absent from output): 0.0006 (56/88154 chars)
self-reported unassigned characters (mean): 0.0001
total experience exact: 58/60
mean confidence, correct items: 0.907; wrong items: 0.846

recall by layout:
layout                name     email     title   company     dates   bullets    listed instituti
docx_plain            1.00      1.00      1.00      1.00      1.00      1.00      1.00      1.00
docx_sidebar          1.00      1.00      1.00      1.00      1.00      1.00      1.00      1.00
docx_styled           1.00      1.00      1.00      1.00      1.00      1.00      1.00      1.00
pdf_classic           1.00      1.00      1.00      1.00      1.00      1.00      1.00      1.00
pdf_compact           1.00      1.00      1.00      1.00      1.00      1.00      1.00      1.00
pdf_long              1.00      1.00      1.00      1.00      1.00      1.00      1.00      1.00
pdf_sidebar           1.00      1.00      1.00      1.00      1.00      1.00      1.00      1.00
pdf_two_column        1.00      1.00      1.00      1.00      1.00      1.00      1.00      0.75
txt_indented          1.00      1.00      0.91      0.91      0.91      0.88      1.00      1.00
txt_plain             1.00      1.00      1.00      1.00      1.00      1.00      1.00      1.00

all thresholds met
```

This is a synthetic corpus: 60 generated resumes in 10 layouts, with invented people. It measures whether the parser handles the layouts the generator can draw. It says little about the resumes you have. Precision and recall are set-based per field; roles are matched by start date; "content loss" is the share of ground-truth characters (names, titles, companies, bullets, skills) that appear nowhere in the output. The floors are measured values minus 0.04.

## Limits

- English only. Section wording, month names, degrees and the location list are English and US-centric.
- No OCR ships. `OcrEngine` in `extract/ocr.py` is the interface; without one a scan is refused.
- Pages with two columns of fewer than three rows each, or whose rows line up one for one, are read as a table.
- A school name that wraps in a narrow column is repaired only when the last word is alone on its line ("University").
- In indented text files a wrapped bullet can swallow the header that follows it (recall for the `txt_indented` layout is below 1.0 in the table above).
- Fonts that map ligatures to private glyphs lose them; standard ligatures are normalised.
- DOCX text boxes are read as their own column; pictures of text are not.
- Not supported: `.doc`, `.rtf`, images. They raise `unsupported_format`.
- Names set in capitals get a lower confidence (0.65) because the same shape is also a heading.
- Dates are not localised beyond a set of dash characters; "Jan" and "Janvier" are not both understood.
- The default reference for "Present" is the newest date in the file, so a resume whose latest date is old understates a current role unless `--as-of` is given.
- Skills outside the taxonomy are only reported from skills lists.

## Safety

Input is bounded before and during parsing: file size (5 MB), page count (10), words per page, lines, the expanded size of a DOCX archive (zip bombs), and wall-clock time (20 s, checked between stages). Each refusal has its own error class and code: `file_too_large`, `too_many_pages`, `too_complex`, `parse_timeout`, `malformed_file`, `encrypted_file`, `scanned_document`, `unsupported_format`, `empty_file`. The HTTP endpoint (below) enforces the size cap while the upload streams.

```bash
pip install -e '.[api]'
uvicorn resume_parser.api:app
curl -F file=@examples/sidebar.pdf localhost:8000/parse
```

## Testing

```bash
pip install -e '.[dev]'
ruff check . && ruff format --check .
mypy
pytest
resume-parse eval
```

`pytest` runs 120 tests, including property tests (Hypothesis) for date ranges, section order, idempotence, wrapped-line joining and the experience total. `mypy` runs in strict mode over the package and the tests. CI runs the same five commands.

## Layout

```text
src/resume_parser/
  extract/    pdf.py docx.py text.py ocr.py        bytes to a Document of Lines
  layout/     reading_order.py furniture.py wrap.py glyphs.py
  sections.py contact.py experience.py education.py skills.py misc_sections.py
  dates.py timeline.py conservation.py policy.py schema.py serialize.py
  evalkit/    truth.py blocks.py render_*.py corpus.py metrics.py run.py thresholds.json
  cli.py explain.py api.py
tests/        unit, property and end-to-end tests
examples/     synthetic resumes
```

MIT licensed.
