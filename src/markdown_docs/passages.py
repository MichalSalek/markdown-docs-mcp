"""How an answer is written. The agent, the terminal and the log get their text from here."""

from collections.abc import Sequence
from typing import NamedTuple

from .config import Kind
from .index import Passage
from .search import Hit, SearchResult

ANSWER_CHARS = 8000  # for the passages together; the list of further documents adds up to about 2000
SMALLEST_CUT = 300  # less room than this is not worth a part of a passage
HEADING_CHARS = 90

KIND_MEANINGS: dict[Kind, str] = {
    "current": "in force",
    "history": "plans, reviews, changelogs; may be outdated",
    "content": "written for the public, for example a blog",
}

SEARCH_THE_FILES = (
    "Search the Markdown files directly (grep for the key term) before concluding it is undocumented."
)
NOTHING_FOUND = f"No matching passage in this project's documentation. {SEARCH_THE_FILES}"
WEAK_MATCH = f"WEAK MATCH: these passages probably do not answer the question. {SEARCH_THE_FILES}"
FURTHER = "Next in the ranking (text not shown):"
CUT = "\n[...cut, open the file]"


class WrittenAnswer(NamedTuple):
    text: str
    shown: tuple[Hit, ...]  # the hits whose text fitted in


def write_answer(result: SearchResult) -> WrittenAnswer:
    """Plain text for the calling model: a warning if there is one, passages, then documents named without text."""
    if not result.hits:
        return WrittenAnswer(NOTHING_FOUND, ())
    entries = write_passages(result.hits)
    shown = result.hits[: len(entries)]
    left_out = [hit.passage for hit in result.hits[len(entries) :]]  # named, so that the answer hides nothing
    parts = [WEAK_MATCH] if result.weak else []
    parts += entries
    if named := [*left_out, *result.further]:
        parts.append("\n".join([FURTHER, *(f"- {describe(p)} | {last_heading(p)}" for p in named)]))
    return WrittenAnswer("\n\n".join(parts), shown)


def write_passages(hits: Sequence[Hit]) -> list[str]:
    """Passages with a header each, best first, as many as ANSWER_CHARS allows."""
    entries: list[str] = []
    room = ANSWER_CHARS
    for number, hit in enumerate(hits, start=1):
        entry = write_passage(number, hit.passage)
        if len(entry) > room:
            if room < SMALLEST_CUT:
                break
            entry = entry[: room - len(CUT)] + CUT
        entries.append(entry)
        room -= len(entry) + 2
    return entries


def write_passage(number: int, passage: Passage) -> str:
    lines = [f"[{number}] {describe(passage)}", " > ".join(passage.headings), passage.text]
    return "\n".join(line for line in lines if line)


def describe(passage: Passage) -> str:
    return f"{place(passage)} | {passage.kind}"


def place(passage: Passage) -> str:
    return f"{passage.path}:{passage.start}-{passage.end}"


def last_heading(passage: Passage) -> str:
    return passage.headings[-1][:HEADING_CHARS] if passage.headings else "no heading"
