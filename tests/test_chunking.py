"""Pieces of a document: heading trails, line numbers, code blocks and tables."""

import time

from markdown_docs.chunking import split_markdown


def test_headings_form_a_trail_and_lines_point_at_the_source() -> None:
    source = "# A\nintro\n\n## B\ntext b\n\n### C\ntext c\n\n## D\ntext d\n"
    pieces = split_markdown(source, 500)
    assert [p.headings for p in pieces] == [("A",), ("A", "B"), ("A", "B", "C"), ("A", "D")]
    lines = source.splitlines()
    for piece in pieces:
        assert lines[piece.start - 1] == piece.text.splitlines()[0]
        assert lines[piece.end - 1] == piece.text.splitlines()[-1]


def test_heading_without_body_is_kept_only_in_the_trail() -> None:
    pieces = split_markdown("# A\n\n## B\ntext\n", 500)
    assert [p.headings for p in pieces] == [("A", "B")]


def test_hash_inside_code_is_not_a_heading() -> None:
    pieces = split_markdown("# A\n```sh\n# comment\nrun\n```\nafter\n", 500)
    assert len(pieces) == 1
    assert "# comment" in pieces[0].text


def test_longer_fence_contains_a_shorter_one() -> None:
    pieces = split_markdown("# A\n````md\n```\n# no\n```\n````\n# B\nb\n", 500)
    assert [p.headings for p in pieces] == [("A",), ("B",)]


def test_long_code_block_is_cut_into_closed_blocks() -> None:
    code = "\n".join(f"line {i}" for i in range(100))
    pieces = split_markdown(f"# A\n```py\n{code}\n```\n", 300)
    assert len(pieces) > 2
    for piece in pieces:
        assert piece.text.count("```") == 2
        assert len(piece.text) <= 320
    assert "line 99" in pieces[-1].text


def test_long_table_repeats_its_header() -> None:
    rows = "\n".join(f"| row {i} | value {i} |" for i in range(60))
    pieces = split_markdown(f"# A\n| name | value |\n|---|---|\n{rows}\n", 300)
    assert len(pieces) > 2
    assert all("| name | value |\n|---|---|" in p.text for p in pieces)
    assert sum(p.text.count("| row ") for p in pieces) == 60


def test_long_paragraph_is_cut_after_a_sentence_and_nothing_is_lost() -> None:
    text = " ".join(f"Sentence number {i} describes a rule." for i in range(80))
    pieces = split_markdown(f"# A\n{text}\n", 400)
    assert all(len(p.text) <= 420 for p in pieces)
    assert all(p.text.endswith(".") for p in pieces)
    assert " ".join(p.text for p in pieces).split() == ["#", "A", *text.split()]


def test_text_before_the_first_heading_is_indexed() -> None:
    pieces = split_markdown("---\nweight: 1\n---\nlead\n# A\nbody\n", 500)
    assert pieces[0].headings == ()
    assert "lead" in pieces[0].text


def test_closing_marks_are_not_part_of_a_heading() -> None:
    headings = [piece.headings[-1] for piece in split_markdown("# Setup ##\na\n# C#\nb\n# ###\nc\n", 500)]
    assert headings == ["Setup", "C#", "###"]


def test_very_long_lines_do_not_slow_the_reading_down() -> None:
    started = time.perf_counter()
    split_markdown(f"# a{' ' * 200_000}b\n{'#' * 200_000}\n{'| ' * 100_000}\n{'x' * 2_000_000}\n", 500)
    assert time.perf_counter() - started < 2


def test_code_inside_a_sentence_does_not_open_a_block() -> None:
    pieces = split_markdown("# Billing\nRun:\n```npm run billing```\n\n# Refunds\ntext\n", 500)
    assert [piece.headings for piece in pieces] == [("Billing",), ("Refunds",)]


def test_block_closes_with_a_tab_after_the_mark_but_not_when_indented() -> None:
    pieces = split_markdown("# A\n```md\n    ```\n# no\n```\t\n# B\ntext\n", 500)
    assert [piece.headings for piece in pieces] == [("A",), ("B",)]


def test_underlined_and_indented_headings() -> None:
    source = "Guide\n=====\n\nintro\n\nSetup\n---\ntext\n\n  ### Linux\nmore\n\ntwo\nlines\n---\nend\n"
    pieces = split_markdown(source, 500)
    assert [piece.headings for piece in pieces] == [
        ("Guide",),
        ("Guide", "Setup"),
        ("Guide", "Setup", "Linux"),
    ]
    assert pieces[1].text == "Setup\n---\ntext"
    assert split_markdown("Guide\n=====\n\nSetup\n-----\n", 500) == []


def test_rare_characters_do_not_shift_the_line_numbers() -> None:
    (piece,) = split_markdown("one\u2028still one\x0cstill one\n\ntwo\n", 500)
    assert (piece.start, piece.end) == (1, 3)


def test_title_above_the_text_leads_the_trail() -> None:
    page = '---\ntitle: "Pods"\nweight: 10\n---\nlead\n\n## Limits\nbody\n'
    assert [piece.headings for piece in split_markdown(page, 500)] == [("Pods",), ("Pods", "Limits")]
    empty = "---\ntitle:\nweight: 10\n---\nlead\n"
    assert [piece.headings for piece in split_markdown(empty, 500)] == [()]
    same = "---\ntitle: Pods\n---\n# Pods\nbody\n"
    assert [piece.headings for piece in split_markdown(same, 500)] == [("Pods",), ("Pods",)]


def test_parts_of_a_long_block_point_at_their_own_lines() -> None:
    source = "# A\n" + "\n".join(f"Line number {i} with a text." for i in range(60)) + "\n"
    lines = source.splitlines()
    pieces = split_markdown(source, 300)
    assert len(pieces) > 3
    for piece in pieces:
        assert piece.text.replace("\n\n", "\n").splitlines() == lines[piece.start - 1 : piece.end]


def test_code_block_that_is_never_closed_keeps_every_line() -> None:
    code = "\n".join(f"line {i}" for i in range(60))
    pieces = split_markdown(f"# A\n````md\n{code}\n```\n", 300)
    assert pieces[-1].text.endswith("line 59\n```\n````")
    assert all(piece.text.count("````") == 2 for piece in pieces)


def test_table_with_a_header_longer_than_half_of_a_piece_does_not_repeat_it() -> None:
    header = f"| {'name ' * 40}|\n|---|"
    rows = "\n".join(f"| row {i} |" for i in range(60))
    pieces = split_markdown(f"# A\n\n{header}\n{rows}\n", 300)
    assert sum("name" in piece.text for piece in pieces) == 1
    assert sum(piece.text.count("| row ") for piece in pieces) == 60


def test_empty_document_gives_nothing() -> None:
    assert (
        split_markdown("", 500)
        == split_markdown("\n\n", 500)
        == split_markdown("# Only a heading\n", 500)
        == []
    )
