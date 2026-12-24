"""Weights of document kinds, copies, further documents and a second ranking."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pytest

from markdown_docs.config import KindRules
from markdown_docs.index import DocumentIndex, Snapshot
from markdown_docs.lexical import Scores
from markdown_docs.search import Blend, Question, SearchResult, fuse, search

DEPOSITS = "# Deposits\n\nThe deposit is released after {} days.\n"


def ask(index: DocumentIndex, text: str, blend: Blend | None = None, **options) -> SearchResult:
    return search(index.refresh(), Question(text, **options), index.project.search, blend)


def paths(result: SearchResult) -> list[str]:
    return [hit.passage.path for hit in result.hits]


@pytest.mark.parametrize("kind", ["history", "content"])
def test_document_in_force_comes_before_the_other_kinds(make_index, kind: str) -> None:
    files = {"a/other.md": DEPOSITS.format("two"), "b/rule.md": DEPOSITS.format("thirty-three")}
    index = make_index(files, kinds=KindRules(**{kind: ("a/**",)}))
    assert paths(ask(index, "When is the deposit released?")) == ["b/rule.md", "a/other.md"]
    assert paths(ask(index, "When is the deposit released?", kind=kind)) == ["a/other.md"]


def test_kind_with_weight_zero_is_still_found_when_it_is_asked_for(make_index) -> None:
    index = make_index(
        {"a/old.md": DEPOSITS.format("two")}, kinds=KindRules(history=("a/**",)), history_weight=0
    )
    assert paths(ask(index, "deposit released")) == []
    assert paths(ask(index, "deposit released", kind="history")) == ["a/old.md"]


def test_many_passages_of_one_document_do_not_hide_the_next_one(make_index) -> None:
    log = "# Log\n" + "".join(f"\n## Entry {n}\nDeposit released, deposit released.\n" for n in range(300))
    files = {
        "log.md": log,
        "rule.md": "# Rule\n\nA deposit, among many other things that are described here.\n",
    }
    assert "rule.md" in paths(ask(make_index(files), "deposit released"))


def test_equal_weights_leave_the_order_to_the_words(make_index) -> None:
    files = {"a/other.md": DEPOSITS.format("two"), "b/rule.md": DEPOSITS.format("thirty-three")}
    index = make_index(files, kinds=KindRules(history=("a/**",)), history_weight=1)
    assert paths(ask(index, "When is the deposit released?"))[0] == "a/other.md"


def test_ignored_paths_are_left_out(make_index) -> None:
    index = make_index({"a.md": DEPOSITS.format("two"), "b.md": DEPOSITS.format("three")})
    assert paths(ask(index, "deposit released", ignored_paths=frozenset({"a.md"}))) == ["b.md"]


def test_keywords_reach_an_answer_written_in_other_words(make_index) -> None:
    index = make_index(
        {"a.md": DEPOSITS.format("two"), "locks.md": "# Decision\n\nRow locks follow the rank.\n"}
    )
    assert paths(ask(index, "In which sequence are records reserved?")) == []
    assert paths(ask(index, "In which sequence are records reserved?", keywords="row lock order")) == [
        "locks.md"
    ]


def test_copies_and_one_long_document_leave_room_for_others(make_index) -> None:
    long = "# Deposits\n" + "".join(
        f"\n## Part {i}\nDeposit released, deposit number {i}.\n" for i in range(6)
    )
    copy = "# Deposits\n\nDeposit released in a copy.\n"
    files = {"long.md": long, "copy1.md": copy, "copy2.md": copy, "other.md": DEPOSITS.format("two")}
    found = paths(ask(make_index(files), "deposit released"))
    assert found.count("long.md") == 2
    assert len({"copy1.md", "copy2.md"} & set(found)) == 1
    assert "other.md" in found


def test_place_of_a_copy_is_still_named(make_index) -> None:
    copy = "# Deposits\n\nDeposit released in a copy.\n"
    result = ask(make_index({"a/copy.md": copy, "b/copy.md": copy}), "deposit released")
    assert paths(result) == ["a/copy.md"]
    assert [passage.path for passage in result.further] == ["b/copy.md"]


def test_further_documents_are_named_once_and_never_repeat_a_hit(make_index) -> None:
    files = {f"{i}.md": f"# File {i}\n\nRule number {i}.\n\n## B\nSecond rule {i}.\n" for i in range(9)}
    result = ask(make_index(files), "rule number", limit=2)
    further = [passage.path for passage in result.further]
    assert len(further) == len(set(further)) == 5
    assert not set(further) & set(paths(result))


@dataclass(frozen=True)
class ByFirstLetter:
    """Prefers the documents in the order of `letters`; the last ones are not found at all."""

    letters: str

    def scores(self, snapshot: Snapshot, query: str) -> Scores:
        places = [self.letters.find(passage.path[0]) for passage in snapshot.passages]
        return np.array(
            [len(self.letters) - place if place >= 0 else 0 for place in places], dtype=np.float32
        )


@pytest.fixture
def order(make_index) -> Callable[[float], str]:
    texts = {"a": "nothing", "b": "deposit", "c": "deposit released released", "d": "deposit released"}
    index = make_index({f"{name}.md": f"# {name}\n\n{text}\n" for name, text in texts.items()})

    def order(weight: float) -> str:
        result = ask(index, "deposit released", Blend(ByFirstLetter("abc"), weight))
        return "".join(path[0] for path in paths(result))

    return order


def test_weight_moves_the_order_from_the_words_to_the_other_ranking(order) -> None:
    assert order(0) == "cdb"
    assert order(0.3) == "cbda"
    assert order(0.7) == "bcad"
    assert order(1) == "abc"


def test_equal_sums_keep_the_order_of_the_first_ranking() -> None:
    assert fuse([[1, 2], [2, 1]], [0.5, 0.5]) == [1, 2]
    assert fuse([[], [3]], [0.5, 0.5]) == [3]
    assert fuse([[1], [2]], [1, 0]) == [1]
