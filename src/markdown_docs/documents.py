"""Which files belong to the project and what kind each one is."""

import glob
import os
import re
import stat
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import NamedTuple

from .chunking import read_blocks
from .config import ConfigError, Kind, KindRules, Project

SUFFIXES = (".md", ".mdx", ".markdown")
# Skipped only outside git, where no ignore rules say what is generated. Hidden folders are skipped there as well.
GENERATED_FOLDERS = frozenset({"node_modules", "vendor", "venv", "dist", "build", "target", "__pycache__"})
# A tracked file is listed as "mode hash stage<TAB>name", a new one as just its name.
TRACKED = re.compile(r"(\d{6}) [0-9a-f]+ \d\t(.*)", re.DOTALL)
SUBMODULE_MODE = "160000"

HEADER_LINES = 25
# A line "status: ...", in the front matter, in a quote, in bold or as a heading with the value below it.
STATUS = re.compile(r"[>\s*_#-]*status[*_\s]*(?::(.*))?", re.IGNORECASE)
OUTDATED = re.compile(
    r"\W*(?:superseded|deprecated|obsolete|archived|historical|rejected|withdrawn|retired|replaced)\b"
    r"|.*\b(?:superseded|replaced) by\b",
    re.IGNORECASE,
)


class Stamp(NamedTuple):
    """Changes whenever the file does. The change time also reveals permissions that were given back."""

    size: int
    modified_ns: int
    changed_ns: int


@dataclass(frozen=True)
class Skipped:
    path: str
    reason: str


def find_documents(project: Project) -> dict[str, Stamp]:
    """Every Markdown file of the project with its stamp, by path relative to the root."""
    return {path: found for path, found in survey(project) if isinstance(found, Stamp)}


def skipped_documents(project: Project) -> list[Skipped]:
    return [found for _, found in survey(project) if isinstance(found, Skipped)]


def survey(project: Project) -> Iterator[tuple[str, Stamp | Skipped]]:
    for path in markdown_files(project.root):
        yield path, examine(project, path)


def examine(project: Project, path: str) -> Stamp | Skipped:
    if not is_text(path):
        return Skipped(ascii(path), "its name is not valid UTF-8, so no answer could contain it")
    if matches(path, project.exclude):
        return Skipped(path, "excluded in the configuration")
    try:
        status = os.lstat(os.path.join(project.root, path))
    except FileNotFoundError:
        return Skipped(path, "deleted, but git still lists it")
    except OSError as error:
        return Skipped(path, f"cannot be read: {error.strerror}")
    if stat.S_ISLNK(status.st_mode):
        return Skipped(path, "a link to another file")
    if not stat.S_ISREG(status.st_mode):
        return Skipped(path, "not a regular file")
    return Stamp(status.st_size, status.st_mtime_ns, status.st_ctime_ns)


def markdown_files(root: Path, folder: str = "") -> Iterator[str]:
    """Paths below `folder`, relative to the root. This runs for every question, so it works on plain strings.

    In a repository: files that git tracks or would add. Elsewhere: every file outside hidden and generated folders.
    A repository inside the folder, submodules included, is listed with its own ignore rules.
    """
    names = git_listing(root / folder)
    if names is None:
        yield from walk(root, folder)
        return
    for name in names:
        if is_markdown(name):
            yield folder + name
        elif name.endswith("/") and is_repository(root / folder / name):
            yield from markdown_files(root, folder + name)


def git_listing(folder: Path) -> set[str] | None:
    """Names relative to the folder, a repository inside it with a slash at the end; None outside a repository."""
    command = ["git", "-C", str(folder), "ls-files", "--stage", "--others", "--exclude-standard", "-z"]
    try:
        run = subprocess.run(command, check=False, capture_output=True)
        problem = run.stderr.decode(errors="replace").strip() if run.returncode else ""
    except FileNotFoundError:
        run, problem = None, "git is not installed"
    if run is None or problem:
        if any((parent / ".git").exists() for parent in (folder, *folder.parents)):
            # Reading the folder anyway would serve the files that the repository ignores.
            raise ConfigError(f"{folder} is a git repository, but its files cannot be listed: {problem}")
        return None
    names: set[str] = set()
    for entry in os.fsdecode(run.stdout).split("\0"):
        tracked = TRACKED.fullmatch(entry)
        name = tracked[2] if tracked else entry
        names.add(f"{name}/" if tracked and tracked[1] == SUBMODULE_MODE else name)
    return names


def walk(root: Path, folder: str) -> Iterator[str]:
    try:
        entries = list(os.scandir(root / folder))
    except OSError:  # No permission to look inside, or gone since its parent was read.
        return
    for entry in entries:
        path = folder + entry.name
        if entry.is_dir(follow_symlinks=False):
            inner = f"{path}/"
            if is_repository(root / inner):
                yield from markdown_files(root, inner)
            elif is_searched_folder(entry.name):
                yield from walk(root, inner)
        elif is_markdown(entry.name):
            yield path


def is_markdown(name: str) -> bool:
    return name.lower().endswith(SUFFIXES)


def is_searched_folder(name: str) -> bool:
    return name not in GENERATED_FOLDERS and not name.startswith(".")


def is_repository(folder: Path) -> bool:
    return (folder / ".git").exists() and not folder.is_symlink()


def is_text(name: str) -> bool:
    try:
        name.encode()
    except UnicodeEncodeError:
        return False
    return True


def kind_of(path: str, source: str, rules: KindRules) -> Kind:
    """What a document says about itself wins over its place, unless the file itself is named as current."""
    if path in rules.current:
        return "current"
    if calls_itself_outdated(source, rules.history_text):
        return "history"
    if matches(path, rules.current):
        return "current"
    if matches(path, rules.content):
        return "content"
    if matches(path, rules.history):
        return "history"
    return "current"


def calls_itself_outdated(source: str, history_text: re.Pattern[str] | None = None) -> bool:
    top = "\n".join(source.split("\n", HEADER_LINES)[:HEADER_LINES])
    lines = [line.text for block in read_blocks(top) if block.kind != "code" for line in block.lines]
    if history_text and history_text.search("\n".join(lines)):
        return True
    for number, line in enumerate(lines):
        if status := STATUS.fullmatch(line):
            below = (text for text in lines[number + 1 :] if text.strip("=- "))
            value = (status[1] or "").strip() or next(below, "")
            if OUTDATED.match(value):
                return True
    return False


def matches(path: str, patterns: tuple[str, ...]) -> bool:
    return any(expression(pattern).match(path) for pattern in patterns)


@cache
def expression(pattern: str) -> re.Pattern[str]:
    return re.compile(glob.translate(pattern, recursive=True, include_hidden=True, seps="/"))
