"""The evaluation harness: determinism of the corpus, honesty of the scorer, bite of the gate."""

from __future__ import annotations

import copy

from resume_parser.evalkit.corpus import LAYOUTS, generate
from resume_parser.evalkit.metrics import Counts, Scoreboard, norm
from resume_parser.evalkit.run import check, load_thresholds, run_eval


def test_corpus_is_reproducible_from_the_seed() -> None:
    a = generate(len(LAYOUTS), 7)
    b = generate(len(LAYOUTS), 7)
    assert [s.data for s in a] == [s.data for s in b]
    assert {s.layout for s in a} == set(LAYOUTS)


def test_different_seeds_give_different_people() -> None:
    assert generate(1, 1)[0].truth.name != generate(1, 2)[0].truth.name or (
        generate(1, 1)[0].data != generate(1, 2)[0].data
    )


def test_truth_contains_no_real_contact_details() -> None:
    for sample in generate(20, 3):
        assert sample.truth.email.endswith("@example.com")
        assert sample.truth.phone_digits[3:6] == "555"


def test_counts_do_not_hide_false_positives_or_misses() -> None:
    board = Scoreboard()
    board.score("x", "f", {"a": 1.0, "wrong": 0.9}, {"a", "missed"})
    c = board.fields["f"]
    assert (c.true_positive, c.false_positive, c.false_negative) == (1, 1, 1)
    assert c.precision == 0.5 and c.recall == 0.5
    assert board.wrong_confidence == [0.9] and board.correct_confidence == [1.0]


def test_empty_prediction_has_zero_recall_not_a_perfect_score() -> None:
    board = Scoreboard()
    board.score("x", "f", {}, {"a", "b"})
    assert board.fields["f"].recall == 0.0
    assert Counts().precision == 1.0  # nothing predicted and nothing expected is not an error


def test_normalisation_ignores_case_dashes_and_spacing() -> None:
    assert norm("  Built  the\u2013thing. ") == norm("built the-thing")


def test_small_run_meets_the_committed_thresholds() -> None:
    report = run_eval(len(LAYOUTS) * 2, 1000, enforce=False)
    thresholds = load_thresholds()
    # A 20-resume run is noisier than the default 60, so allow a wider margin here;
    # `resume-parse eval` enforces the exact thresholds.
    loose = copy.deepcopy(thresholds)
    for kind in ("precision", "recall"):
        loose[kind] = {k: max(0.0, v - 0.15) for k, v in loose[kind].items()}
    assert check(report.board, loose) == []


def test_the_gate_fails_when_the_parser_gets_worse() -> None:
    report = run_eval(len(LAYOUTS), 1000, enforce=False)
    board = report.board
    board.fields["experience.title"].false_negative += 1000
    board.lost_chars += board.total_chars
    failures = check(board, load_thresholds())
    assert any("experience.title" in f for f in failures)
    assert any("content loss" in f for f in failures)
