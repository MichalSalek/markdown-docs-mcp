"""When a result is reported as a weak match."""

from collections.abc import Callable
from dataclasses import replace

import pytest

from markdown_docs.search import Question, search, strength

FILES = {
    "deposits.md": "# Deposits\n\nThe deposit is released two days after the return.\n",
    "backups.md": "# Backups\n\nThe database is copied every night. Copies are kept for thirty days.\n",
    "opening.md": "# Opening hours\n\nThe workshop is open on Tuesday and on Saturday morning.\n",
}
LONG = "deposit released after which delay exactly, please explain"


@pytest.fixture
def ask(make_index) -> Callable[..., tuple[bool, float]]:
    index = make_index(FILES)

    def ask(
        text: str, keywords: str = "", threshold: float = index.project.search.weak_below
    ) -> tuple[bool, float]:
        question = Question(text, keywords)
        snapshot = index.refresh()
        result = search(snapshot, question, replace(index.project.search, weak_below=threshold))
        return result.weak, strength(snapshot, question, result.hits)

    return ask


@pytest.mark.parametrize(
    ("text", "keywords"),
    [
        ("How long do we keep backups?", ""),
        ("How long do we keep backups?", "retention days"),
        ("How long do we keep backups?", "retention days copies database kept delete old archive policy"),
        ("When does a member get the deposit back?", "released return"),
        ("On which days can I come to the workshop?", "opening hours"),
    ],
)
def test_answered_question_is_not_weak_with_few_or_many_keywords(ask, text: str, keywords: str) -> None:
    assert not ask(text, keywords)[0]


@pytest.mark.parametrize("keywords", ["", "football final", "final score match winner team league"])
def test_question_about_something_else_is_weak(ask, keywords: str) -> None:
    assert ask("Which football team won the cup in the end?", keywords)[0]


def test_threshold_is_the_configured_strength(ask) -> None:
    _, found = ask(LONG, "deposit")
    assert not ask(LONG, "deposit", found - 0.001)[0]
    assert ask(LONG, "deposit", found + 0.001)[0]


def test_short_question_contained_whole_in_a_passage_is_not_weak(ask) -> None:
    assert not ask("deposit released", threshold=10)[0]


def test_keywords_do_not_count_as_contained(ask) -> None:
    assert ask("who won the football cup", "deposit", threshold=10)[0]


@pytest.mark.parametrize(("files", "text"), [(FILES, "xyzzy"), (FILES, "???"), ({}, "deposit")])
def test_nothing_found_is_weak(make_index, files: dict[str, str], text: str) -> None:
    index = make_index(files)
    result = search(index.refresh(), Question(text), index.project.search)
    assert result.weak and not result.hits
