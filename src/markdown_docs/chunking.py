"""Split Markdown by headings into pieces that keep code blocks and tables readable."""

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Literal, NamedTuple

# A line may be indented by up to three spaces and still be a heading or a fence.
HEADING = re.compile(r" {0,3}(#{1,6})[ \t]+(\S.*)")
UNDERLINE = re.compile(r" {0,3}(=+|-{2,})[ \t]*")
# After an opening ``` there is no further backtick on the line; otherwise it is code inside a sentence.
FENCE = re.compile(r" {0,3}(?:(`{3,})[^`]*|(~{3,}).*)")
FRONT_MATTER = re.compile(r"---\n(.*?)\n---\n", re.DOTALL)
TITLE = re.compile(r"^title:[ \t]*(\S.*)$", re.MULTILINE)
TABLE_RULE = re.compile(r"[\s|:\-]+")
SENTENCE_ENDS = (". ", "? ", "! ", "; ")

BlockKind = Literal["text", "code", "table"]


@dataclass(frozen=True)
class Piece:
    headings: tuple[str, ...]
    start: int  # first and last line in the file, counted from 1
    end: int
    text: str


class Line(NamedTuple):
    number: int
    text: str


class Heading(NamedTuple):
    level: int
    text: str
    lines: int  # 1, or 2 when it is marked by a line below it


@dataclass
class Block:
    """Lines that belong together: a paragraph, a fenced code block or a table. A heading starts a new block."""

    kind: BlockKind
    lines: list[Line] = field(default_factory=list)
    heading: Heading | None = None

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)

    @property
    def is_bare_heading(self) -> bool:
        return self.heading is not None and len(self.lines) == self.heading.lines


def split_markdown(source: str, limit: int) -> list[Piece]:
    """Pieces of about `limit` characters. A heading without text gives no piece, only a step in the trail below it."""
    pieces: list[Piece] = []
    title = front_matter_title(source)
    for headings, blocks in sections(source):
        if title and headings[:1] != (title,):
            headings = (title, *headings)
        if len(blocks) > 1 or not blocks[0].is_bare_heading:
            pieces.extend(pack(headings, blocks, limit))
    return pieces


def front_matter_title(source: str) -> str:
    """Site generators keep the title of a page above its text, where no heading repeats it."""
    front_matter = FRONT_MATTER.match(source)
    title = TITLE.search(front_matter[1]) if front_matter else None
    return title[1].strip(" \t\"'") if title else ""


def sections(source: str) -> Iterator[tuple[tuple[str, ...], list[Block]]]:
    """The blocks under each heading, with the trail of headings that leads there."""
    trail: list[Heading] = []
    current: list[Block] = []
    for block in read_blocks(source):
        if block.heading:
            if current:
                yield tuple(heading.text for heading in trail), current
            level = block.heading.level
            trail = [*(above for above in trail if above.level < level), block.heading]
            current = []
        current.append(block)
    if current:
        yield tuple(heading.text for heading in trail), current


def read_blocks(source: str) -> Iterator[Block]:
    block = Block("text")
    fence = ""  # the mark that opened the current code block
    # Only the ends of lines that editors count as well: splitlines() also cuts at rarer characters.
    lines = source.removesuffix("\n").split("\n")
    for line in (Line(number, text) for number, text in enumerate(lines, start=1)):
        if fence:
            block.lines.append(line)
            if closes(fence, line.text):
                fence = ""
                yield block
                block = Block("text")
            continue
        if heading := underlined_heading(block, line.text):
            block.lines.append(line)
            block.heading = heading
            continue
        opening = FENCE.fullmatch(line.text)
        heading = read_heading(line.text)
        kind: BlockKind = "table" if line.text.lstrip().startswith("|") else "text"
        if opening or heading or not line.text.strip() or kind != block.kind:
            if block.lines:
                yield block
            block = Block("code" if opening else kind, heading=heading)
        if opening:
            fence = opening[1] or opening[2]
        if line.text.strip():
            block.lines.append(line)
    if block.lines:
        yield block


def read_heading(line: str) -> Heading | None:
    """Marks at the end do not count: "# Setup ##" is the heading "Setup"."""
    found = HEADING.fullmatch(line)
    if not found:
        return None
    text = found[2].rstrip()
    without_marks = text.rstrip("#")
    return Heading(len(found[1]), without_marks.rstrip() if without_marks.endswith((" ", "\t")) else text, 1)


def underlined_heading(above: Block, line: str) -> Heading | None:
    """A single line of text with === or --- right below it."""
    if above.kind != "text" or above.heading or len(above.lines) != 1:
        return None
    text = above.lines[0].text.strip()
    if not UNDERLINE.fullmatch(line) or not any(character.isalnum() for character in text):
        return None
    return Heading(1 if "=" in line else 2, text, 2)


def closes(fence: str, line: str) -> bool:
    """A code block ends at the same mark, at least as long, alone on its line."""
    mark = line.strip()
    return mark.startswith(fence) and not mark.strip(fence[0]) and not line.startswith("    ")


def pack(headings: tuple[str, ...], blocks: list[Block], limit: int) -> list[Piece]:
    """Put neighbouring blocks together until the limit; a block that is too long is cut first."""
    pieces: list[Piece] = []
    waiting: list[Piece] = []
    size = 0
    heading_ends = blocks[0].lines[0].number + blocks[0].heading.lines - 1 if blocks[0].heading else 0
    for block in blocks:
        for part in cut(headings, block, limit):
            # The heading alone would make a piece that answers nothing.
            if waiting and size + len(part.text) > limit and waiting[-1].end != heading_ends:
                pieces.append(join(waiting))
                waiting, size = [], 0
            waiting.append(part)
            size += len(part.text) + 2
    return [*pieces, join(waiting)] if waiting else pieces


def join(parts: list[Piece]) -> Piece:
    return Piece(parts[0].headings, parts[0].start, parts[-1].end, "\n\n".join(part.text for part in parts))


def cut(headings: tuple[str, ...], block: Block, limit: int) -> list[Piece]:
    """The block whole, or parts of it that are valid Markdown on their own."""
    if len(block.text) <= limit:
        return [Piece(headings, block.lines[0].number, block.lines[-1].number, block.text)]
    before, body, after = frame(block, limit)
    room = max(limit - len(before) - len(after), limit // 2)
    return [
        Piece(
            headings,
            group[0].number,
            group[-1].number,
            before + "\n".join(line.text for line in group) + after,
        )
        for group in groups(body, room)
    ]


def frame(block: Block, limit: int) -> tuple[str, list[Line], str]:
    """What every part of a cut block repeats before and after its own lines: the fence, or the table header."""
    first, *rest = block.lines
    if block.kind == "code" and (opening := FENCE.fullmatch(first.text)):
        fence = opening[1] or opening[2]
        if rest and closes(fence, rest[-1].text):
            rest = rest[:-1]
        return f"{first.text}\n", rest, f"\n{fence}"
    if block.kind == "table" and len(rest) > 1 and TABLE_RULE.fullmatch(rest[0].text):
        header = f"{first.text}\n{rest[0].text}\n"
        if len(header) <= limit // 2:
            return header, rest[1:], ""
    return "", block.lines, ""


def groups(lines: list[Line], room: int) -> Iterator[list[Line]]:
    """Consecutive lines that fit in `room` together; a line that does not fit alone is split."""
    group: list[Line] = []
    size = 0
    for line in lines:
        for text in split_line(line.text, room):
            if group and size + len(text) + 1 > room:
                yield group
                group, size = [], 0
            group.append(Line(line.number, text))
            size += len(text) + 1
    if group:
        yield group


def split_line(text: str, room: int) -> Iterator[str]:
    """Cut an over-long line after a sentence, else after a space, else anywhere."""
    start = 0
    while len(text) - start > room:
        window = text[start : start + room]
        end = max(window.rfind(mark) + 1 for mark in SENTENCE_ENDS)
        if end < room // 3:
            end = window.rfind(" ")
        if end < room // 3:
            end = room
        yield window[:end].rstrip()
        start += end
        while text[start : start + 1] == " ":
            start += 1
    yield text[start:]
