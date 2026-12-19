"""Command line: ``resume-parse FILE`` and ``resume-parse eval``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from .errors import ResumeParserError
from .explain import explain
from .limits import Limits
from .parser import ParseOptions, parse_bytes
from .serialize import to_json

EXIT_OK = 0
EXIT_BELOW_THRESHOLD = 1
EXIT_REFUSED = 2


def _as_of(text: str) -> date:
    if text == "today":
        return date.today()  # noqa: DTZ011 - an explicit opt-in; the default never reads the clock
    try:
        return date.fromisoformat(text if len(text) > 7 else f"{text}-01")
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM, YYYY-MM-DD or 'today', got {text!r}") from exc


def _parse_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="resume-parse",
        description="Parse a PDF, DOCX or text resume into JSON. Use 'resume-parse eval' to run the "
        "synthetic-corpus evaluation.",
    )
    p.add_argument("file", type=Path, help="resume file (.pdf, .docx, .txt)")
    p.add_argument(
        "--explain",
        action="store_true",
        help="print a readable report with evidence instead of JSON",
    )
    p.add_argument(
        "--as-of",
        type=_as_of,
        metavar="DATE",
        help="what 'Present' means: YYYY-MM, YYYY-MM-DD or 'today' (default: the latest date in the file)",
    )
    p.add_argument(
        "--min-confidence", type=float, default=0.5, help="withhold fields below this (default 0.5)"
    )
    p.add_argument("--max-seconds", type=float, default=Limits().max_seconds, help="time budget per file")
    return p


def _eval_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="resume-parse eval", description="Score the parser on a generated synthetic corpus."
    )
    p.add_argument("--count", type=int, default=None, help="number of resumes (default 60)")
    p.add_argument("--seed", type=int, default=None, help="first seed (default 1000)")
    p.add_argument("--no-enforce", action="store_true", help="print the report without checking thresholds")
    p.add_argument(
        "--dump",
        type=Path,
        metavar="DIR",
        help="write the generated resumes to DIR (and a truth.json per file) instead of scoring them",
    )
    return p


def _refuse(exc: ResumeParserError) -> int:
    print(json.dumps({"error": {"code": exc.code, "message": exc.message}}), file=sys.stderr)
    return EXIT_REFUSED


def _run_parse(argv: Sequence[str]) -> int:
    args = _parse_parser().parse_args(argv)
    try:
        data = args.file.read_bytes()
    except OSError as exc:
        print(json.dumps({"error": {"code": "unreadable", "message": str(exc)}}), file=sys.stderr)
        return EXIT_REFUSED
    limits = Limits(max_seconds=args.max_seconds)
    options = ParseOptions(min_confidence=args.min_confidence, as_of=args.as_of)
    try:
        resume = parse_bytes(data, args.file.name, limits=limits, options=options)
    except ResumeParserError as exc:
        return _refuse(exc)
    print(explain(resume) if args.explain else to_json(resume))
    return EXIT_OK


def _run_eval(argv: Sequence[str]) -> int:
    args = _eval_parser().parse_args(argv)
    try:
        from .evalkit.corpus import generate
        from .evalkit.run import DEFAULT_COUNT, DEFAULT_SEED, run_eval
    except ModuleNotFoundError as exc:  # reportlab is an optional extra
        print(
            f"the evaluation needs the 'eval' extra: pip install 'resume-parser[eval]' ({exc.name})",
            file=sys.stderr,
        )
        return EXIT_REFUSED
    if args.dump:
        args.dump.mkdir(parents=True, exist_ok=True)
        for sample in generate(args.count or DEFAULT_COUNT, DEFAULT_SEED if args.seed is None else args.seed):
            (args.dump / sample.filename).write_bytes(sample.data)
            (args.dump / f"{sample.filename}.truth.json").write_text(sample.truth_json(), encoding="utf-8")
        print(f"wrote {args.count or DEFAULT_COUNT} resumes to {args.dump}")
        return EXIT_OK
    report = run_eval(
        args.count or DEFAULT_COUNT,
        DEFAULT_SEED if args.seed is None else args.seed,
        enforce=not args.no_enforce,
    )
    print(report.render())
    return EXIT_BELOW_THRESHOLD if report.failures else EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "eval":
        return _run_eval(args[1:])
    return _run_parse(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
