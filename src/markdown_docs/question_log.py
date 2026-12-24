"""Questions the agents asked, kept on this machine. Off unless the configuration names a file."""

import logging
import sqlite3
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .config import ConfigError, Kind

TABLE = """
CREATE TABLE IF NOT EXISTS questions (
    asked_at TEXT, project TEXT, question TEXT, keywords TEXT, kind TEXT, passages TEXT, weak INTEGER, milliseconds INTEGER
)"""


@dataclass(frozen=True)
class AskedQuestion:
    question: str
    keywords: str
    kind: Kind | None
    places: tuple[str, ...]  # path:start-end of each passage in the answer
    weak: bool
    milliseconds: int


class QuestionLog:
    """The best source of new test questions, above all those with a weak match."""

    def __init__(self, file: Path, keep_days: int) -> None:
        self._keep = timedelta(days=keep_days)
        self._lock = threading.Lock()
        try:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch(mode=0o600)  # Nobody else on this computer needs to read the questions.
            # Two sessions may write to one file; the answer should not wait long for the other one.
            self._database = sqlite3.connect(file, timeout=1, check_same_thread=False)
            with self._database:
                self._database.execute(TABLE)
                self._remove_old()
        except (OSError, sqlite3.Error) as error:
            raise ConfigError(f"The questions cannot be kept in {file}: {error}") from None

    def add(self, project: str, asked: AskedQuestion) -> None:
        row = (
            moment(datetime.now(UTC)),
            project,
            asked.question,
            asked.keywords,
            asked.kind,
            "\n".join(asked.places),
            asked.weak,
            asked.milliseconds,
        )
        try:
            with self._lock, self._database:
                self._database.execute("INSERT INTO questions VALUES (?, ?, ?, ?, ?, ?, ?, ?)", row)
                self._remove_old()
        except sqlite3.Error as error:  # A locked or full log must not cost the agent its answer.
            logging.getLogger(__name__).warning("question not logged: %s", error)

    def _remove_old(self) -> None:
        oldest = moment(datetime.now(UTC) - self._keep)
        self._database.execute("DELETE FROM questions WHERE asked_at < ?", (oldest,))


def moment(time: datetime) -> str:
    return time.isoformat(timespec="seconds")
