"""Vectors are computed once per text and kept on the disk. The model itself is replaced here."""

from pathlib import Path

import numpy as np
import pytest

from markdown_docs import vectors
from markdown_docs.vectors import MeaningRanker

WORDS = ("deposit", "drill", "ladder")


@pytest.fixture
def embedded(monkeypatch) -> list[str]:
    """Texts that were given to the model."""
    texts: list[str] = []

    class Model:
        def encode(self, batch: list[str], normalize_embeddings: bool) -> np.ndarray:
            assert normalize_embeddings
            texts.extend(batch)
            found = np.array(
                [[float(word in text) for word in WORDS] + [0.1] for text in batch], dtype=np.float32
            )
            return found / np.linalg.norm(found, axis=1, keepdims=True)

    monkeypatch.setattr(vectors, "load_model", lambda _: Model())
    return texts


FILES = {f"{word}.md": f"# {word}\n\nA text.\n" for word in WORDS}


def test_only_new_texts_are_computed_also_after_a_restart(
    make_index, write, tmp_path: Path, embedded
) -> None:
    index = make_index(FILES)
    assert MeaningRanker(tmp_path).prepare(index.refresh()) == 3
    write(index.project.root, {"saw.md": "# saw\n\nA text.\n"})
    assert MeaningRanker(tmp_path).prepare(index.refresh()) == 1
    assert [text.split("\n")[0] for text in embedded] == [
        "passage: drill",
        "passage: ladder",
        "passage: deposit",
        "passage: saw",
    ]


def test_closest_passage_has_the_highest_score(make_index, tmp_path: Path, embedded) -> None:
    snapshot = make_index(FILES).refresh()
    ranker = MeaningRanker(tmp_path)
    scores = ranker.scores(snapshot, "Which drill?")
    assert snapshot.passages[int(scores.argmax())].path == "drill.md"
    ranker.scores(snapshot, "Which drill?")
    assert embedded.count("query: Which drill?") == 1


def test_passages_beyond_the_candidates_score_nothing(
    make_index, tmp_path: Path, embedded, monkeypatch
) -> None:
    monkeypatch.setattr(vectors, "CANDIDATES", 1)
    scores = MeaningRanker(tmp_path).scores(make_index(FILES).refresh(), "Which drill?")
    assert np.count_nonzero(scores) == 1


def test_empty_project(make_index, tmp_path: Path, embedded) -> None:
    assert MeaningRanker(tmp_path).scores(make_index({}).refresh(), "drill").shape == (0,)
