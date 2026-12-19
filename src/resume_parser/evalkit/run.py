"""Run the parser over the synthetic corpus and judge it against committed thresholds."""

from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from datetime import date
from importlib import resources
from typing import Any

from ..errors import ResumeParserError
from ..parser import ParseOptions, parse_bytes
from ..serialize import to_json
from .corpus import generate
from .metrics import Scoreboard, score_sample
from .truth import AS_OF_MONTH

DEFAULT_COUNT = 60
DEFAULT_SEED = 1000
AS_OF = date(AS_OF_MONTH // 12, AS_OF_MONTH % 12 + 1, 1)
#: Fields shown per layout in the breakdown.
LAYOUT_FIELDS = (
    "contact.name",
    "contact.email",
    "experience.title",
    "experience.company",
    "experience.dates",
    "experience.bullets",
    "skills.listed",
    "education.institution",
)


@dataclass(slots=True)
class EvalReport:
    board: Scoreboard
    count: int
    seed: int
    layouts: list[str]
    failures: list[str] = field(default_factory=list)

    def render(self) -> str:
        b = self.board
        rows = [
            f"Synthetic corpus: {self.count} resumes, seeds {self.seed}..{self.seed + self.count - 1}, "
            f"{len(set(self.layouts))} layouts. Numbers describe this corpus only.",
            "",
            f"{'field':<26}{'truth':>7}{'pred':>7}{'precision':>11}{'recall':>9}",
        ]
        for name in sorted(b.fields):
            c = b.fields[name]
            rows.append(f"{name:<26}{c.truth:>7}{c.predicted:>7}{c.precision:>11.3f}{c.recall:>9.3f}")
        loss = b.lost_chars / b.total_chars if b.total_chars else 0.0
        rows += [
            "",
            f"content loss (truth text absent from output): {loss:.4f} "
            f"({b.lost_chars}/{b.total_chars} chars)",
            f"self-reported unassigned characters (mean): {statistics.fmean(b.unassigned_ratios):.4f}",
            f"total experience exact: {b.months_correct}/{b.months_total}",
            f"mean confidence, correct items: {statistics.fmean(b.correct_confidence):.3f}; "
            f"wrong items: {statistics.fmean(b.wrong_confidence) if b.wrong_confidence else 0.0:.3f}",
            "",
            "recall by layout:",
        ]
        header = f"{'layout':<16}" + "".join(f"{f.split('.')[-1][:9]:>10}" for f in LAYOUT_FIELDS)
        rows.append(header)
        for layout in sorted(b.by_layout):
            cells = b.by_layout[layout]
            rows.append(f"{layout:<16}" + "".join(f"{cells[f].recall:>10.2f}" for f in LAYOUT_FIELDS))
        if b.errors:
            rows += ["", "parse errors:", *b.errors]
        if self.failures:
            rows += ["", "FAILED thresholds:", *self.failures]
        else:
            rows += ["", "all thresholds met"]
        return "\n".join(rows)


def load_thresholds() -> dict[str, Any]:
    text = resources.files("resume_parser.evalkit").joinpath("thresholds.json").read_text("utf-8")
    result: dict[str, Any] = json.loads(text)
    return result


def check(board: Scoreboard, thresholds: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    for name, floor in thresholds["precision"].items():
        got = board.fields[name].precision if name in board.fields else 0.0
        if got < floor:
            failures.append(f"precision {name}: {got:.3f} < {floor}")
    for name, floor in thresholds["recall"].items():
        got = board.fields[name].recall if name in board.fields else 0.0
        if got < floor:
            failures.append(f"recall {name}: {got:.3f} < {floor}")
    loss = board.lost_chars / board.total_chars if board.total_chars else 0.0
    if loss > thresholds["content_loss_max"]:
        failures.append(f"content loss: {loss:.4f} > {thresholds['content_loss_max']}")
    months = board.months_correct / board.months_total if board.months_total else 0.0
    if months < thresholds["total_months_exact_min"]:
        failures.append(f"total experience exact: {months:.3f} < {thresholds['total_months_exact_min']}")
    if board.errors:
        failures.append(f"{len(board.errors)} generated files raised parse errors")
    if board.nondeterministic:
        failures.append(f"non-deterministic output for {board.nondeterministic}")
    return failures


def run_eval(count: int = DEFAULT_COUNT, seed: int = DEFAULT_SEED, *, enforce: bool = True) -> EvalReport:
    board = Scoreboard()
    samples = generate(count, seed)
    options = ParseOptions(as_of=AS_OF)
    for sample in samples:
        try:
            first = parse_bytes(sample.data, sample.filename, options=options)
            again = parse_bytes(sample.data, sample.filename, options=options)
        except ResumeParserError as exc:
            board.errors.append(f"  {sample.filename}: {exc.code}: {exc.message}")
            continue
        if to_json(first) != to_json(again):
            board.nondeterministic.append(sample.filename)
        score_sample(board, sample.layout, sample.truth, first)
    report = EvalReport(board, count, seed, [s.layout for s in samples])
    if enforce:
        report.failures = check(board, load_thresholds())
    return report
