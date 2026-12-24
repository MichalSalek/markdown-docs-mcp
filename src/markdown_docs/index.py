"""The passages of a project as an immutable snapshot, refreshed when a question arrives."""

import hashlib
import threading
import time
from collections import deque
from dataclasses import dataclass
from functools import cached_property
from pathlib import PurePosixPath

import numpy as np
import numpy.typing as npt

from .chunking import split_markdown
from .config import KINDS, Kind, Project
from .documents import Stamp, find_documents, kind_of, matches
from .lexical import LexicalIndex, Vocabulary

# Files whose name says nothing about their subject; their folder does.
NAMED_BY_FOLDER = frozenset({"readme", "index", "_index", "agents", "claude", "skill"})
REMEMBERED_REFRESHES = 50


@dataclass(frozen=True)
class Passage:
    path: str
    kind: Kind
    headings: tuple[str, ...]
    start: int
    end: int
    text: str

    @property
    def searched_text(self) -> str:
        """The heading trail and the file name tell what a passage from the middle of a section is about."""
        file = PurePosixPath(self.path)
        label = file.parent.name if file.stem.lower() in NAMED_BY_FOLDER else file.stem
        return f"{label}\n{' > '.join(self.headings)}\n{self.text}"

    @cached_property
    def key(self) -> str:
        """Equal for equal searched texts, so that an unchanged passage is not read again."""
        return hashlib.sha256(self.searched_text.encode()).hexdigest()[:32]


@dataclass(frozen=True)
class Snapshot:
    """What one question sees: it never changes, also when the files do."""

    passages: tuple[Passage, ...]
    kinds: npt.NDArray[np.int8]  # one per passage: its place in KINDS
    words: LexicalIndex
    files: int

    def paths_matching(self, patterns: tuple[str, ...]) -> frozenset[str]:
        paths = {passage.path for passage in self.passages}
        return frozenset(path for path in paths if matches(path, patterns))


@dataclass(frozen=True)
class Refresh:
    at: float
    changed: int
    removed: int
    seconds: float


class DocumentIndex:
    """The only place with changing state. Several threads may ask at once."""

    def __init__(self, project: Project) -> None:
        self.project = project
        self.refreshes: deque[Refresh] = deque(maxlen=REMEMBERED_REFRESHES)
        self._lock = threading.Lock()
        self._stamps: dict[str, Stamp] = {}
        self._passages: dict[str, tuple[Passage, ...]] = {}
        self._vocabulary = Vocabulary()
        self.snapshot = self._take_snapshot({})

    def refresh(self) -> Snapshot:
        """Read the files that changed since the last question and return the current snapshot."""
        with self._lock:
            started = time.perf_counter()
            stamps = find_documents(self.project)
            changed = [path for path, stamp in stamps.items() if self._stamps.get(path) != stamp]
            removed = self._stamps.keys() - stamps.keys()
            if changed or removed:
                kept = {path: found for path, found in self._passages.items() if path in stamps}
                passages = kept | {path: read_passages(self.project, path) for path in changed}
                self.snapshot = self._take_snapshot(passages)
                # Only now, so that a failure above is tried again with the next question.
                self._passages, self._stamps = passages, stamps
                seconds = round(time.perf_counter() - started, 3)
                self.refreshes.append(Refresh(time.time(), len(changed), len(removed), seconds))
            return self.snapshot

    def _take_snapshot(self, by_path: dict[str, tuple[Passage, ...]]) -> Snapshot:
        passages = tuple(passage for path in sorted(by_path) for passage in by_path[path])
        words = LexicalIndex(self._vocabulary, [(passage.key, passage.searched_text) for passage in passages])
        self._vocabulary.forget_except({passage.key for passage in passages})
        kinds = np.array([KINDS.index(passage.kind) for passage in passages], dtype=np.int8)
        return Snapshot(passages, kinds, words, len(by_path))


def read_passages(project: Project, path: str) -> tuple[Passage, ...]:
    try:
        source = (project.root / path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:  # Vanished or unreadable: without passages until its stamp changes.
        return ()
    kind = kind_of(path, source, project.kinds)
    return tuple(
        Passage(path, kind, piece.headings, piece.start, piece.end, piece.text)
        for piece in split_markdown(source, project.search.passage_chars)
    )
