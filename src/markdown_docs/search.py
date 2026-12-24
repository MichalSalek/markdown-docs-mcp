"""Rank the passages of a snapshot for one question and choose what to show."""

import math
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from .config import KINDS, Kind, SearchSettings
from .index import Passage, Snapshot
from .lexical import Scores

BLENDED = 100  # passages of each ranking that take part in a blend
FURTHER = 5  # documents named after the passages, without their text
RANK_CONSTANT = 60  # usual in reciprocal rank fusion: neighbouring places differ little from each other
# A short question is answered when one passage contains nearly all of it, whatever its score.
CONTAINED = 0.8


@dataclass(frozen=True)
class Question:
    """`keywords` are the caller's guess at the words of the answer: terms, synonyms, another language."""

    text: str
    keywords: str = ""
    kind: Kind | None = None
    limit: int = 5
    ignored_paths: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Hit:
    passage: Passage
    score: float  # BM25 before the weight of the document kind
    coverage: float  # share of the question found in the passage, without the keywords


@dataclass(frozen=True)
class SearchResult:
    hits: tuple[Hit, ...] = ()
    weak: bool = True  # the passages probably do not answer the question
    further: tuple[Passage, ...] = ()  # the best passage of each next document


class Ranker(Protocol):
    """A second opinion on the order of passages, for example by meaning. Higher is better, 0 means not found."""

    def scores(self, snapshot: Snapshot, query: str) -> Scores: ...


@dataclass(frozen=True)
class Blend:
    ranker: Ranker
    weight: float  # 0 leaves the order to the words, 1 to the ranker


def search(
    snapshot: Snapshot, question: Question, settings: SearchSettings, blend: Blend | None = None
) -> SearchResult:
    words = word_scores(snapshot, question)
    ranking = rank(snapshot, question, settings, words)
    if blend:
        other = rank(snapshot, question, settings, blend.ranker.scores(snapshot, question.text))
        ranking = fuse([ranking[:BLENDED], other[:BLENDED]], [1 - blend.weight, blend.weight])
    return present(snapshot, question, settings, ranking)


def word_scores(snapshot: Snapshot, question: Question) -> Scores:
    scores = snapshot.words.scores(question.text)
    return scores + snapshot.words.scores(question.keywords) if question.keywords else scores


def rank(snapshot: Snapshot, question: Question, settings: SearchSettings, scores: Scores) -> list[int]:
    """Positions of all passages with a score, best first, after the document kinds are weighted."""
    if question.kind:  # Within one kind its weight changes nothing, and a weight of 0 must not hide it.
        weighted = np.where(snapshot.kinds == KINDS.index(question.kind), scores, 0)
    else:
        weights = np.array([settings.kind_weight(kind) for kind in KINDS], dtype=np.float32)
        weighted = scores * weights[snapshot.kinds]
    if question.ignored_paths:
        weighted[[passage.path in question.ignored_paths for passage in snapshot.passages]] = 0
    best = np.argsort(-weighted, kind="stable")[: np.count_nonzero(weighted > 0)]
    positions: list[int] = best.tolist()
    return positions


def fuse(rankings: Sequence[Sequence[int]], weights: Sequence[float]) -> list[int]:
    """Weighted reciprocal rank fusion. Equal sums keep the order of the first ranking, then of the next one."""
    sums: dict[int, float] = {}
    for ranking, weight in zip(rankings, weights, strict=True):
        for place, position in enumerate(ranking, start=1):
            sums[position] = sums.get(position, 0.0) + weight / (RANK_CONSTANT + place)
    return sorted((position for position in sums if sums[position] > 0), key=lambda position: -sums[position])


def present(
    snapshot: Snapshot, question: Question, settings: SearchSettings, ranking: Sequence[int]
) -> SearchResult:
    """Turn a ranking into an answer."""
    scores = word_scores(snapshot, question)
    shown = list(choose(snapshot, ranking, question.limit, settings.passages_per_file))
    hits = tuple(
        Hit(
            snapshot.passages[position],
            float(scores[position]),
            snapshot.words.coverage(question.text, position),
        )
        for position in shown
    )
    weak = strength(snapshot, question, hits) < settings.weak_below and all(
        hit.coverage < CONTAINED for hit in hits
    )
    return SearchResult(hits, weak, further_documents(snapshot, ranking, hits))


def choose(snapshot: Snapshot, ranking: Sequence[int], limit: int, per_file: int) -> Iterator[int]:
    """The best passages without copies and without more than `per_file` from one document."""
    texts: set[str] = set()
    taken: Counter[str] = Counter()
    for position in ranking:
        passage = snapshot.passages[position]
        if len(texts) == limit:
            return
        if passage.text not in texts and taken[passage.path] < per_file:
            texts.add(passage.text)
            taken[passage.path] += 1
            yield position


def further_documents(snapshot: Snapshot, ranking: Sequence[int], hits: Sequence[Hit]) -> tuple[Passage, ...]:
    """The next documents of the ranking, each named once. A copy of a passage above is named too: it is another place."""
    paths = {hit.passage.path for hit in hits}
    further: list[Passage] = []
    for passage in (snapshot.passages[position] for position in ranking):
        if len(further) == FURTHER:
            break
        if passage.path not in paths:
            paths.add(passage.path)
            further.append(passage)
    return tuple(further)


def strength(snapshot: Snapshot, question: Question, hits: Sequence[Hit]) -> float:
    """The best score, made comparable between questions. Low means that the passages probably do not answer.

    A longer question collects more points by chance, about as the square root of what it asks for.
    """
    asked = snapshot.words.weight(question.text) + snapshot.words.weight(question.keywords)
    return max((hit.score for hit in hits), default=0.0) / math.sqrt(asked or 1.0)
