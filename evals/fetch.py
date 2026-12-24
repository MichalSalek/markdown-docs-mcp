"""Fetch the documentation the questions are about, at the commits they were written for.

    uv run python evals/fetch.py

Nothing of it is kept in this repository. Kubernetes documentation: CC BY 4.0, The Kubernetes Authors.
Backstage documentation: Apache-2.0, The Backstage Authors.
"""

import subprocess
from pathlib import Path
from typing import NamedTuple

FOLDER = Path(__file__).parent / "corpora"


class Corpus(NamedTuple):
    name: str
    url: str
    commit: str
    folders: tuple[str, ...]


CORPORA = (
    Corpus(
        "kubernetes",
        "https://github.com/kubernetes/website",
        "d30121430c3031305838af148e6ee6e975d8d32d",
        ("content/en/docs", "content/en/blog", "content/pl"),
    ),
    Corpus(
        "backstage",
        "https://github.com/backstage/backstage",
        "c0844327254fe8386e500a28a1ebd3f93fabbee9",
        ("docs", "beps"),
    ),
)


def fetch(corpus: Corpus) -> None:
    folder = FOLDER / corpus.name

    def git(*arguments: str) -> None:
        subprocess.run(["git", "-C", str(folder), *arguments], check=True)

    if not folder.exists():
        folder.mkdir(parents=True)
        git("init", "--quiet")
        git("remote", "add", "origin", corpus.url)
        git("sparse-checkout", "set", *corpus.folders)
    git("fetch", "--quiet", "--depth", "1", "--filter", "blob:none", "origin", corpus.commit)
    git("checkout", "--quiet", "--detach", corpus.commit)
    print(f"{corpus.name}: {corpus.commit[:12]} in {folder}")


if __name__ == "__main__":
    for corpus in CORPORA:
        fetch(corpus)
