"""Word search: BM25 over words and their beginnings.

A longer word counts twice: as it is written and by its first letters. The second stands in for grammar. Forms of one
word usually begin alike, so "deposit" finds "deposits" and, in an inflected language, the other cases, without a
dictionary or a stemmer. The exact form still scores higher.
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Collection, Sequence
from typing import NamedTuple

import numpy as np
import numpy.typing as npt

BEGINNING = 4  # letters
# The usual constants of BM25: how fast repeating a word stops helping, and how much a long passage is held back.
REPETITION = 1.5
LENGTH = 0.75

Scores = npt.NDArray[np.float32]
Terms = npt.NDArray[np.int32]

WORD = re.compile(r"[^\W_]+")  # letters and digits of any script
# Accents of Latin letters, vowel signs of Indic scripts and the like: they would otherwise cut a word in two.
MARKS = re.compile(f"[{''.join(c for c in map(chr, range(0x10000)) if unicodedata.category(c)[0] == 'M')}]+")
STROKES = str.maketrans("\u0142\u00df", "ls")  # letters that do not decompose into a letter and a mark


def fold(text: str) -> str:
    """Lower case without accents, so that a question typed without them still matches."""
    text = text.lower()
    if text.isascii():
        return text
    return MARKS.sub("", unicodedata.normalize("NFKD", text.translate(STROKES)))


def terms_of(text: str) -> list[str]:
    """What the text is matched by: every word, and the beginning of every longer one."""
    words = WORD.findall(fold(text))
    return words + [word[:BEGINNING] for word in words if len(word) > BEGINNING]


class Counts(NamedTuple):
    """How often each term occurs in one passage."""

    terms: Terms
    frequencies: npt.NDArray[np.int32]
    length: int


class Vocabulary:
    """Numbers of the terms, shared by successive indexes, so that an unchanged passage is read only once."""

    def __init__(self) -> None:
        self.numbers: dict[str, int] = {}
        self._counts: dict[str, Counts] = {}

    def counts(self, key: str, text: str) -> Counts:
        found = self._counts.get(key)
        if found is None:
            counted = Counter(terms_of(text))
            numbers = [self.numbers.setdefault(term, len(self.numbers)) for term in counted]
            frequencies = np.array(list(counted.values()), dtype=np.int32)
            found = Counts(np.array(numbers, dtype=np.int32), frequencies, counted.total())
            self._counts[key] = found
        return found

    def forget_except(self, keys: Collection[str]) -> None:
        for key in self._counts.keys() - set(keys):
            del self._counts[key]


class LexicalIndex:
    """Fixed statistics of one set of passages. Terms added to the vocabulary later do not affect it."""

    def __init__(self, vocabulary: Vocabulary, passages: Sequence[tuple[str, str]]) -> None:
        self._vocabulary = vocabulary
        counts = [vocabulary.counts(key, text) for key, text in passages]
        self.size = len(counts)
        self.terms = [passage.terms for passage in counts]
        lengths = np.array([passage.length for passage in counts], dtype=np.float32)
        term = np.concatenate([np.empty(0, np.int32), *self.terms])
        frequency = np.concatenate([np.empty(0, np.int32), *(passage.frequencies for passage in counts)])
        passage = np.repeat(np.arange(self.size), [len(terms) for terms in self.terms])

        # In how many passages each term occurs.
        self.spread = np.bincount(term, minlength=len(vocabulary.numbers))
        # A term found in a single passage has rarity 1. Without this unit the scores would grow with the size of the
        # documentation, and no fixed number could tell a weak match.
        unit = inverse_frequency(self.size, np.array([1]))[0] if self.size else 1.0
        self.rarity = inverse_frequency(self.size, self.spread) / unit

        # Weights of all passages, grouped by term: those of term t are at ends[t] to ends[t + 1].
        order = np.argsort(term, kind="stable")
        self._ends = np.concatenate([[0], np.cumsum(self.spread)])
        self._passages = passage[order]
        average = max(float(lengths.mean()), 1.0) if self.size else 1.0
        held_back = REPETITION * (1 - LENGTH + LENGTH * lengths / average)
        weights = frequency / (frequency + held_back[passage]) * self.rarity[term]
        self._weights = weights[order].astype(np.float32)

    def scores(self, query: str) -> Scores:
        """BM25 of every passage for the query, in units of a term that occurs in a single passage."""
        scores = np.zeros(self.size, dtype=np.float32)
        for term in self._known_terms(query)[0]:
            span = slice(self._ends[term], self._ends[term + 1])
            scores[self._passages[span]] += self._weights[span]
        return scores

    def coverage(self, query: str, position: int) -> float:
        """Share of the query found in one passage, from 0 to 1. A rare term counts for more than a common one."""
        known = self._known_terms(query)[0]
        found = self.rarity[known][np.isin(known, self.terms[position])]
        return float(found.sum()) / (self.weight(query) or 1.0)

    def weight(self, query: str) -> float:
        """Rarity of all terms of the query together: how much it asks for. A term found nowhere counts as 1."""
        known, unknown = self._known_terms(query)
        return float(self.rarity[known].sum()) + unknown

    def _known_terms(self, query: str) -> tuple[list[int], int]:
        """Numbers of the query's terms that occur in some passage, and how many terms occur in none."""
        wanted = set(terms_of(query))
        numbers = [self._vocabulary.numbers.get(term, len(self.spread)) for term in wanted]
        known = [number for number in numbers if number < len(self.spread) and self.spread[number]]
        return sorted(known), len(wanted) - len(known)


def inverse_frequency(passages: int, spread: npt.NDArray[np.int_]) -> npt.NDArray[np.float64]:
    """How much a term says about a passage, given in how many of them it occurs."""
    return np.log((passages - spread + 0.5) / (spread + 0.5) + 1)
