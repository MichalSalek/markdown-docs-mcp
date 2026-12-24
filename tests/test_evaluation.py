"""The counts of a measurement and the file with questions."""

import json
from pathlib import Path

import pytest

from markdown_docs.config import ConfigError
from markdown_docs.evaluation import Case, answers_without_a_document, evaluate, load_cases

FILES = {
    "rule.md": "# Deposits\n\n## When it is released\nThe deposit is released after two days.\n",
    "report.md": "# Deposit released\n\nWhen is the deposit released? The deposit is released, released.\n",
    "locks.md": "# Locks\n\nRow locks follow the rank.\n",
}
RELEASED = Case(
    "released", "When is the deposit released?", "", frozenset({("rule.md", "when it is released")})
)
LOCKS = Case("locks", "In which sequence are records reserved?", "row lock", frozenset({("locks.md", "")}))
UNKNOWN = Case("unknown", "What is the surface temperature of Jupiter?")


def test_counts(make_index) -> None:
    index = make_index(FILES)
    report = evaluate(index.refresh(), [RELEASED, LOCKS, UNKNOWN], index.project.search)
    assert (report.answerable, report.found, report.listed) == (2, 2, 2)
    assert (report.sections, report.with_section) == (1, 1)
    assert (report.unanswerable, report.caught, report.false_weak, report.missed) == (1, 1, 1, [])
    assert report.hit_rate == 1
    assert report.mean_reciprocal_rank == pytest.approx((1 / 2 + 1) / 2)


def test_without_keywords_the_question_stands_alone(make_index) -> None:
    index = make_index(FILES)
    report = evaluate(index.refresh(), [RELEASED, LOCKS], index.project.search, keywords=False)
    assert (report.found, report.missed, report.hit_rate) == (1, ["locks"], 0.5)


def test_documents_that_quote_the_questions_can_be_ignored(make_index) -> None:
    index = make_index(FILES)
    ignored = frozenset({"report.md"})
    report = evaluate(index.refresh(), [RELEASED], index.project.search, ignored_paths=ignored)
    assert report.mean_reciprocal_rank == 1


def test_no_questions_give_no_rate(make_index) -> None:
    index = make_index(FILES)
    report = evaluate(index.refresh(), [], index.project.search)
    assert (report.hit_rate, report.mean_reciprocal_rank) == (0, 0)


def test_answer_key_without_a_document_is_reported(make_index) -> None:
    moved = Case("moved", "Where?", answers=frozenset({("gone.md", "")}))
    assert answers_without_a_document(make_index(FILES).refresh(), [RELEASED, moved, UNKNOWN]) == ["moved"]


def test_file_with_questions(tmp_path: Path) -> None:
    file = tmp_path / "questions.json"
    entries = [
        {
            "id": "a",
            "question": "When?",
            "keywords": "deposit",
            "answers": [{"path": "rule.md", "heading": "When it is *released*?"}, {"path": "b.md"}],
            "split": "held-out",
        },
        {"id": "b", "question": "What?", "answers": [], "split": "development"},
    ]
    file.write_text(json.dumps(entries), encoding="utf-8")
    first, second = load_cases(file)
    answers = frozenset({("rule.md", "when it is released"), ("b.md", "")})
    assert first == Case("a", "When?", "deposit", answers, "held-out")
    assert first.paths == {"rule.md", "b.md"}
    assert second == Case("b", "What?")


@pytest.mark.parametrize(
    "text",
    [
        "not JSON",
        "\xff",
        '[{"id": "a"}]',
        "[1]",
        '[{"id": "a", "question": 5, "answers": [], "split": "development"}]',
    ],
)
def test_wrong_file_is_named(tmp_path: Path, text: str) -> None:
    file = tmp_path / "questions.json"
    file.write_text(text, encoding="latin-1")
    with pytest.raises(ConfigError, match=r"questions.json does not have the expected shape"):
        load_cases(file)
    with pytest.raises(ConfigError, match="There is no file with questions at"):
        load_cases(tmp_path / "missing.json")
