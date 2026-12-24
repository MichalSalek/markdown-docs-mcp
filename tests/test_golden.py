"""The exact ranking on a small open corpus: order, scores, weak flag and the list of further documents.

A change of the golden file is a change of behaviour. Rewrite it with `UPDATE_GOLDEN=1 uv run pytest` and say in the
commit why the ranking changed.
"""

import json
import os
from pathlib import Path

import pytest

from markdown_docs.index import DocumentIndex
from markdown_docs.passages import describe
from markdown_docs.search import Question, SearchResult, search

GOLDEN = Path(__file__).parent / "golden" / "ranking.json"
QUESTIONS = {
    "plain question": Question("When is the deposit released after a tool is returned?"),
    "with keywords": Question(
        "How long does a member wait for the money back?", "deposit released return days refund"
    ),
    "history only": Question("When is a deposit released?", kind="history"),
    "content only": Question("When is a deposit released?", kind="content"),
    "decision and its replacement": Question(
        "Where do background jobs wait?", "queue Redis PostgreSQL workers"
    ),
    "copied document": Question("How do I restore the database from a nightly copy?", limit=3),
    "table row": Question("What does the code tool_taken mean?", "409 error API"),
    "inside a code block": Question("make migrate seed"),
    "one document has the most passages": Question("reservation extended waiting list cancelled", limit=10),
    "word forms": Question("encrypting backup, restored"),
    "one common word": Question("tool"),
    "outside the documentation": Question("What is the surface temperature of Jupiter?"),
    "outside, with keywords": Question("Which football team won the cup?", "final score match winner"),
    "no known word": Question("xyzzy"),
    "no word at all": Question("???"),
}


def summary(result: SearchResult) -> dict:
    return {
        "weak": result.weak,
        "hits": [[describe(hit.passage), round(hit.score, 3), round(hit.coverage, 3)] for hit in result.hits],
        "more": [describe(passage) for passage in result.further],
    }


def test_golden_file_matches_the_question_list() -> None:
    if not os.environ.get("UPDATE_GOLDEN"):
        assert list(json.loads(GOLDEN.read_text(encoding="utf-8"))) == list(QUESTIONS)


@pytest.mark.parametrize("name", QUESTIONS)
def test_ranking(corpus_index: DocumentIndex, name: str) -> None:
    found = summary(search(corpus_index.refresh(), QUESTIONS[name], corpus_index.project.search))
    if os.environ.get("UPDATE_GOLDEN"):
        golden = json.loads(GOLDEN.read_text(encoding="utf-8")) if GOLDEN.exists() else {}
        golden[name] = found
        ordered = {key: golden[key] for key in QUESTIONS if key in golden}
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(json.dumps(ordered, indent=1) + "\n", encoding="utf-8")
    expected = json.loads(GOLDEN.read_text(encoding="utf-8"))[name]
    assert found["weak"] == expected["weak"]
    assert found["more"] == expected["more"]
    assert [hit[0] for hit in found["hits"]] == [hit[0] for hit in expected["hits"]]
    for hit, wanted in zip(found["hits"], expected["hits"], strict=True):
        assert hit[1:] == pytest.approx(wanted[1:], abs=0.002)
