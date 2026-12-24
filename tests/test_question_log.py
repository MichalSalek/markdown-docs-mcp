"""The optional log of questions."""

import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from markdown_docs.config import ConfigError
from markdown_docs.question_log import AskedQuestion, QuestionLog

ASKED = AskedQuestion("When is it released?", "deposit", "history", ("a.md:1-3", "b.md:2-9"), True, 12)


def rows(file: Path, columns: str) -> list[tuple]:
    with sqlite3.connect(file) as database:
        return database.execute(f"SELECT {columns} FROM questions").fetchall()


def test_question_and_keywords_are_kept_apart(tmp_path: Path) -> None:
    file = tmp_path / "new folder" / "questions.sqlite"
    QuestionLog(file, keep_days=30).add("shop", ASKED)
    assert rows(file, "project, question, keywords, kind, passages, weak, milliseconds") == [
        ("shop", "When is it released?", "deposit", "history", "a.md:1-3\nb.md:2-9", 1, 12)
    ]


def test_old_questions_are_removed(tmp_path: Path) -> None:
    file = tmp_path / "questions.sqlite"
    log = QuestionLog(file, keep_days=30)
    log.add("old", ASKED)
    log.add("recent", ASKED)
    with sqlite3.connect(file) as database:
        for name, days in (("old", 31), ("recent", 29)):
            asked_at = (datetime.now(UTC) - timedelta(days=days)).isoformat(timespec="seconds")
            database.execute("UPDATE questions SET asked_at = ? WHERE project = ?", (asked_at, name))
    log.add("new", ASKED)
    assert rows(file, "project") == [("recent",), ("new",)]


def test_old_questions_are_also_removed_at_the_start(tmp_path: Path) -> None:
    file = tmp_path / "questions.sqlite"
    QuestionLog(file, keep_days=30).add("shop", ASKED)
    with sqlite3.connect(file) as database:
        database.execute("UPDATE questions SET asked_at = '2020-01-01T00:00:00+00:00'")
    QuestionLog(file, keep_days=30)
    assert rows(file, "project") == []


def test_many_threads_write_to_one_log(tmp_path: Path, caplog) -> None:
    file = tmp_path / "questions.sqlite"
    log = QuestionLog(file, keep_days=30)
    with ThreadPoolExecutor(8) as threads:
        list(threads.map(lambda number: log.add(str(number), ASKED), range(200)))
    assert len(rows(file, "project")) == 200
    assert not caplog.records


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such permission")
def test_only_the_owner_may_read_the_log(tmp_path: Path) -> None:
    QuestionLog(tmp_path / "questions.sqlite", keep_days=30)
    assert (tmp_path / "questions.sqlite").stat().st_mode & 0o777 == 0o600


def test_place_that_cannot_be_used_is_named(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="The questions cannot be kept in "):
        QuestionLog(tmp_path, keep_days=30)


def test_broken_log_does_not_cost_the_answer(tmp_path: Path, caplog) -> None:
    file = tmp_path / "questions.sqlite"
    log = QuestionLog(file, keep_days=30)
    with sqlite3.connect(file) as database:
        database.execute("DROP TABLE questions")
    log.add("shop", ASKED)
    assert "question not logged" in caplog.text
