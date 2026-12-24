"""How often the right document is found, measured on questions whose answers are known.

Settings are chosen on the `development` questions. The `held-out` ones say how the search does on something new, and
lose that value once somebody has tuned anything after seeing their results.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, NotRequired, TypedDict, get_args

from pydantic import TypeAdapter, ValidationError

from .config import ConfigError, SearchSettings
from .index import Snapshot
from .search import Blend, Question, SearchResult, search

Split = Literal["development", "held-out"]
SPLITS: tuple[Split, ...] = get_args(Split)


class Place(TypedDict):
    path: str
    heading: NotRequired[str]


class Entry(TypedDict):
    """One question as it is written in the file."""

    id: str
    question: str
    keywords: NotRequired[str]
    answers: list[Place]  # empty when the documentation does not say
    split: Split


ENTRIES = TypeAdapter(list[Entry])


@dataclass(frozen=True)
class Case:
    id: str
    question: str
    keywords: str = ""
    answers: frozenset[tuple[str, str]] = frozenset()  # path and simplified heading
    split: Split = "development"

    @property
    def paths(self) -> frozenset[str]:
        return frozenset(path for path, _ in self.answers)


@dataclass
class Report:
    """Counts over one set of questions. The first group is about questions that have an answer."""

    answerable: int = 0
    found: int = 0  # the right document is among the passages
    with_section: int = 0  # questions whose key names the section
    sections: int = 0  # the right section is among the passages
    listed: int = 0  # the right document is at least named
    false_weak: int = 0  # reported as a weak match although an answer exists
    reciprocal_ranks: float = 0.0
    unanswerable: int = 0
    caught: int = 0  # of those, reported as a weak match
    missed: list[str] = field(default_factory=list)

    @property
    def hit_rate(self) -> float:
        return self.found / self.answerable if self.answerable else 0.0

    @property
    def mean_reciprocal_rank(self) -> float:
        return self.reciprocal_ranks / self.answerable if self.answerable else 0.0


def load_cases(file: Path) -> list[Case]:
    try:
        entries = ENTRIES.validate_json(file.read_bytes())
    except FileNotFoundError:
        raise ConfigError(f"There is no file with questions at {file}") from None
    except ValidationError as error:
        first = error.errors()[0]
        place = ", ".join(str(part) for part in first["loc"]) or "the file"
        raise ConfigError(f"{file} does not have the expected shape: {place}: {first['msg']}") from None
    return [read_case(entry) for entry in entries]


def read_case(entry: Entry) -> Case:
    answers = frozenset((place["path"], simplify(place.get("heading", ""))) for place in entry["answers"])
    return Case(entry["id"], entry["question"], entry.get("keywords", ""), answers, entry["split"])


def simplify(heading: str) -> str:
    """Punctuation and case of a heading change more often than its words."""
    return re.sub(r"[\W_]+", " ", heading).strip().lower()


def evaluate(
    snapshot: Snapshot,
    cases: Sequence[Case],
    settings: SearchSettings,
    *,
    keywords: bool = True,
    ignored_paths: frozenset[str] = frozenset(),
    blend: Blend | None = None,
) -> Report:
    """Ask every question the way an agent does, or without its keywords."""
    report = Report()
    for case in cases:
        question = Question(case.question, case.keywords if keywords else "", ignored_paths=ignored_paths)
        result = search(snapshot, question, settings, blend)
        if case.answers:
            count_answer(report, case, result)
        else:
            report.unanswerable += 1
            report.caught += result.weak
    return report


def count_answer(report: Report, case: Case, result: SearchResult) -> None:
    report.answerable += 1
    report.false_weak += result.weak
    if any(heading for _, heading in case.answers):
        report.with_section += 1
        report.sections += section_found(case, result)
    if place := place_of_document(case, result):
        report.found += 1
        report.reciprocal_ranks += 1 / place
    else:
        report.missed.append(case.id)
    report.listed += bool(place) or any(passage.path in case.paths for passage in result.further)


def place_of_document(case: Case, result: SearchResult) -> int | None:
    places = (place for place, hit in enumerate(result.hits, start=1) if hit.passage.path in case.paths)
    return next(places, None)


def section_found(case: Case, result: SearchResult) -> bool:
    return any(
        (hit.passage.path, simplify(heading)) in case.answers
        for hit in result.hits
        for heading in hit.passage.headings
    )


def answers_without_a_document(snapshot: Snapshot, cases: Sequence[Case]) -> list[str]:
    """Questions whose answer key names a document that is not searched, usually because it was moved."""
    paths = {passage.path for passage in snapshot.passages}
    return [case.id for case in cases if case.paths - paths]
