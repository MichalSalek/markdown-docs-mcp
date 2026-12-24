"""How long an answer may be and what it says about the passages that did not fit."""

from markdown_docs.index import Passage
from markdown_docs.passages import ANSWER_CHARS, CUT, NOTHING_FOUND, write_answer
from markdown_docs.search import Hit, SearchResult


def passage(path: str, text: str = "x" * 1400, headings: tuple[str, ...] = ("A",)) -> Passage:
    return Passage(path, "current", headings, 1, 9, text)


def test_long_answer_keeps_the_limit_and_names_what_it_left_out() -> None:
    hits = tuple(Hit(passage(f"hit{i}.md"), 9.0, 1.0) for i in range(10))
    further = tuple(passage(f"next{i}.md", headings=("H" * 300,)) for i in range(5))
    answer = write_answer(SearchResult(hits, weak=False, further=further))
    assert answer.shown == hits[: len(answer.shown)]
    assert 5 <= len(answer.shown) < 10
    assert len(answer.text) <= ANSWER_CHARS + 2000
    assert CUT in answer.text
    names = [f"hit{i}.md:1-9" for i in range(10)] + [f"next{i}.md:1-9" for i in range(5)]
    assert all(answer.text.count(name) == 1 for name in names)


def test_passage_before_the_first_heading_has_no_heading_line() -> None:
    hit = Hit(passage("a.md", "text", ()), 9.0, 1.0)
    answer = write_answer(SearchResult((hit,), weak=False, further=(passage("b.md", headings=()),)))
    assert answer.text == (
        "[1] a.md:1-9 | current\ntext\n\n"
        "Next in the ranking (text not shown):\n- b.md:1-9 | current | no heading"
    )


def test_nothing_found_sends_the_reader_to_the_files() -> None:
    assert write_answer(SearchResult()) == (NOTHING_FOUND, ())
