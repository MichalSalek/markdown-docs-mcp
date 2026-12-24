"""The snapshot follows the files, and a question always sees one consistent state."""

import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest

from markdown_docs import index as index_module
from markdown_docs.config import KindRules
from markdown_docs.index import DocumentIndex
from markdown_docs.search import Question, SearchResult, search

DOCS = {
    "docs/deposits.md": "# Deposits\n\n## Release\nThe deposit is released two days after the return.\n",
    "docs/old/deposits.md": "# Deposits\n\n## Release\nThe deposit was once released after thirty days.\n",
}
COURIER = "When does the courier collect the parcel?"


def ask(index: DocumentIndex, text: str) -> SearchResult:
    return search(index.refresh(), Question(text), index.project.search)


def paths(result: SearchResult) -> list[str]:
    return [hit.passage.path for hit in result.hits]


def test_added_changed_moved_and_deleted_files_show_in_the_next_answer(make_index, write) -> None:
    index = make_index(DOCS)
    root = index.project.root
    assert "docs/delivery.md" not in paths(ask(index, COURIER))

    write(root, {"docs/delivery.md": "# Delivery\n\nThe courier collects the parcel on Wednesday.\n"})
    assert paths(ask(index, COURIER))[0] == "docs/delivery.md"

    write(
        root,
        {"docs/delivery.md": "# Delivery\n\nNew text.\n\n## Courier\nThe courier collects it on Friday.\n"},
    )
    passage = ask(index, COURIER).hits[0].passage
    assert "Friday" in passage.text and (passage.start, passage.end) == (5, 6)

    (root / "docs/delivery.md").rename(root / "docs/courier.md")
    assert paths(ask(index, COURIER))[0] == "docs/courier.md"
    assert "docs/delivery.md" not in {passage.path for passage in index.snapshot.passages}

    (root / "docs/courier.md").unlink()
    assert "docs/courier.md" not in paths(ask(index, COURIER))


def test_only_changed_files_are_read_again(make_index, write) -> None:
    index = make_index(DOCS)
    first = index.refresh()
    assert index.refresh() is first
    write(index.project.root, {"docs/deposits.md": DOCS["docs/deposits.md"] + "\nMore.\n"})
    assert index.refresh() is not first
    assert [(refresh.changed, refresh.removed) for refresh in index.refreshes] == [(2, 0), (1, 0)]


def test_passage_that_only_moved_down_keeps_its_key(make_index, write) -> None:
    index = make_index(DOCS)
    (before,) = (p for p in index.refresh().passages if p.path == "docs/deposits.md")
    write(
        index.project.root,
        {"docs/deposits.md": DOCS["docs/deposits.md"].replace("\n\n", "\n\nIntro.\n\n", 1)},
    )
    after = next(
        p for p in index.refresh().passages if p.headings == before.headings and p.path == before.path
    )
    assert after.key == before.key
    assert after.start == before.start + 2


def test_failed_refresh_is_tried_again(make_index, write, monkeypatch) -> None:
    index = make_index({**DOCS, "gone.md": "# Gone\n\nText.\n"})
    index.refresh()
    (index.project.root / "gone.md").unlink()
    write(index.project.root, {"new.md": "# New\n\nThe courier comes on Friday.\n"})
    with monkeypatch.context() as broken, pytest.raises(MemoryError):
        broken.setattr(index_module, "split_markdown", Mock(side_effect=MemoryError))
        index.refresh()
    assert {passage.path for passage in index.refresh().passages} == {*DOCS, "new.md"}


def test_mark_at_the_start_of_a_file_is_not_part_of_the_text(make_index) -> None:
    (passage,) = make_index({"a.md": "\ufeff# Title\ntext\n"}).refresh().passages
    assert (passage.headings, passage.text) == (("Title",), "# Title\ntext")


def test_texts_that_are_gone_are_forgotten(make_index, write) -> None:
    index = make_index(DOCS)
    index.refresh()
    for number in range(5):
        write(index.project.root, {"docs/deposits.md": f"# Deposits\n\nVersion {number}.\n"})
        index.refresh()
    assert len(index._vocabulary._counts) == len(index.snapshot.passages)


def test_file_named_readme_is_known_by_its_folder(make_index) -> None:
    index = make_index({"backend/README.md": "# Start\n\nText.\n", "backend/queue.md": "# Start\n\nText.\n"})
    readme, queue = (p.searched_text.splitlines()[0] for p in index.refresh().passages)
    assert (readme, queue) == ("backend", "queue")


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such permission")
def test_unreadable_file_costs_one_refresh_and_returns_when_readable(make_index) -> None:
    index = make_index(DOCS)
    file = index.project.root / "docs/deposits.md"
    file.chmod(0)
    first = index.refresh()
    assert "docs/deposits.md" not in {passage.path for passage in first.passages}
    assert index.refresh() is first
    file.chmod(0o644)
    assert "docs/deposits.md" in {passage.path for passage in index.refresh().passages}


@pytest.mark.skipif(sys.platform != "linux", reason="other systems refuse such a name")
def test_file_name_that_is_not_text_does_not_break_the_project(make_index) -> None:
    index = make_index(DOCS)
    with open(os.fsencode(index.project.root) + b"/z\xff.md", "w") as file:
        file.write("# Deposits\n\nThe deposit is released.\n")
    assert set(paths(ask(index, "When is the deposit released?"))) == set(DOCS)


def test_paths_matching_patterns(make_index) -> None:
    snapshot = make_index(DOCS).refresh()
    assert snapshot.paths_matching(("docs/old/**", "nothing/**")) == {"docs/old/deposits.md"}


def test_kind_is_kept_beside_each_passage(make_index) -> None:
    snapshot = make_index(DOCS, kinds=KindRules(history=("docs/old/**",))).refresh()
    assert [(p.path, p.kind) for p in snapshot.passages] == [
        ("docs/deposits.md", "current"),
        ("docs/old/deposits.md", "history"),
    ]
    assert snapshot.kinds.tolist() == [0, 1]


def test_questions_during_refreshes_see_a_consistent_snapshot(make_index, write) -> None:
    index = make_index({f"docs/{i}.md": f"# File {i}\n\nRule number {i} is old.\n" for i in range(40)})
    index.refresh()
    stop = threading.Event()

    def keep_asking() -> int:
        answers = 0
        while not stop.is_set() or not answers:
            snapshot = index.refresh()
            # Every array of a snapshot describes the same passages, or the search would fail or point elsewhere.
            assert len(snapshot.passages) == len(snapshot.kinds) == snapshot.words.size == snapshot.files
            result = search(snapshot, Question("rule number"), index.project.search)
            assert all(re.search(r"Rule number \d+ is (old|new)", hit.passage.text) for hit in result.hits)
            answers += 1
        return answers

    with ThreadPoolExecutor(6) as threads:
        asking = [threads.submit(keep_asking) for _ in range(6)]
        for step in range(30):
            text = f"# File {step}\n\nRule number {step} is new, word{step}.\n"
            write(index.project.root, {f"docs/{step}.md.tmp": text})
            (index.project.root / f"docs/{step}.md.tmp").replace(index.project.root / f"docs/{step}.md")
            if step % 5 == 0:
                (index.project.root / f"docs/{39 - step // 5}.md").unlink()
        stop.set()
    assert all(thread.result() for thread in asking)
    assert {p.path for p in index.refresh().passages if "is new" in p.text} == {
        f"docs/{i}.md" for i in range(30)
    }


def test_one_refresh_at_a_time(make_index, monkeypatch) -> None:
    index = make_index(DOCS)
    running = 0
    read = index_module.read_passages

    def slow_read(*arguments):
        nonlocal running
        running += 1
        assert running == 1
        time.sleep(0.01)
        running -= 1
        return read(*arguments)

    monkeypatch.setattr(index_module, "read_passages", slow_read)
    with ThreadPoolExecutor(8) as threads:
        assert len({id(snapshot) for snapshot in threads.map(lambda _: index.refresh(), range(8))}) == 1
    assert len(index.refreshes) == 1
