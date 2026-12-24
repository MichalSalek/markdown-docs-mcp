import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from markdown_docs.config import KindRules, Project, SearchSettings
from markdown_docs.index import DocumentIndex

CORPUS = Path(__file__).parent / "corpus"

MakeIndex = Callable[..., DocumentIndex]


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    """The documentation of an invented tool library, copied into a fresh git repository."""
    root = tmp_path / "tool-library"
    shutil.copytree(CORPUS, root)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root


@pytest.fixture
def corpus_index(corpus: Path) -> DocumentIndex:
    kinds = KindRules(history=("docs/archive/**", "CHANGELOG.md"), content=("blog/**",))
    return DocumentIndex(Project("Tool Library", corpus, kinds=kinds, search=SearchSettings(language="en")))


@pytest.fixture
def make_index(tmp_path: Path) -> MakeIndex:
    def make(files: dict[str, str], kinds: KindRules | None = None, **settings: float) -> DocumentIndex:
        root = tmp_path / "docs-under-test"
        root.mkdir()
        write_files(root, files)
        return DocumentIndex(
            Project("Test", root, kinds=kinds or KindRules(), search=SearchSettings(**settings))
        )

    return make


def write_files(root: Path, files: dict[str, str]) -> None:
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")


@pytest.fixture
def write() -> Callable[[Path, dict[str, str]], None]:
    return write_files
