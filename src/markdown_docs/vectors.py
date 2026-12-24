"""A ranking by meaning, to compare with word search. Needs the extra `vectors`.

The server does not use it; evals/RESULTS.md says how it compares. Vectors are kept in one
file and addressed by the text they belong to, so a passage that only moved is not computed again.
"""

import os
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from .index import Snapshot
from .lexical import Scores

MODEL = "intfloat/multilingual-e5-small"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"  # so that a measurement can be repeated
CANDIDATES = 400  # passages that get a score; the others count as not found
BATCH = 1024  # passages computed between two writes to the disk


class MeaningRanker:
    def __init__(self, folder: Path) -> None:
        self._model: Any = None  # loaded on first use: it takes seconds and hundreds of megabytes
        self._file = folder / f"{MODEL.rpartition('/')[2]}.npz"
        self._rows: dict[str, int] = {}
        self._vectors: npt.NDArray[np.float32] | None = None
        self._queries: dict[str, npt.NDArray[np.float32]] = {}
        if self._file.exists():
            with np.load(self._file, allow_pickle=False) as stored:
                self._rows = {key: row for row, key in enumerate(stored["keys"].tolist())}
                self._vectors = stored["vectors"]

    def missing(self, snapshot: Snapshot) -> dict[str, str]:
        """Texts of the passages that have no vector yet."""
        return {p.key: p.searched_text for p in snapshot.passages if p.key not in self._rows}

    def prepare(self, snapshot: Snapshot) -> int:
        """Compute the missing vectors and return how many there were."""
        # Similar lengths together: a batch costs as much as its longest text.
        missing = sorted(self.missing(snapshot).items(), key=lambda item: len(item[1]))
        for start in range(0, len(missing), BATCH):
            batch = missing[start : start + BATCH]
            vectors = self._embed([f"passage: {text}" for _, text in batch])
            self._vectors = vectors if self._vectors is None else np.concatenate([self._vectors, vectors])
            for key, _ in batch:
                self._rows[key] = len(self._rows)
            self._write(self._vectors)
        return len(missing)

    def _write(self, vectors: npt.NDArray[np.float32]) -> None:
        """Replace the file in one step: another process may be reading it."""
        self._file.parent.mkdir(parents=True, exist_ok=True)
        unfinished = self._file.with_name(f"{os.getpid()}.npz")
        np.savez(unfinished, keys=np.array(list(self._rows)), vectors=vectors)
        unfinished.replace(self._file)

    def scores(self, snapshot: Snapshot, query: str) -> Scores:
        self.prepare(snapshot)
        if self._vectors is None or not snapshot.passages:
            return np.zeros(len(snapshot.passages), dtype=np.float32)
        if query not in self._queries:
            self._queries[query] = self._embed([f"query: {query}"])[0]
        rows = [self._rows[passage.key] for passage in snapshot.passages]
        similarity = self._vectors[rows] @ self._queries[query]
        # Similarities of this model sit in a narrow band, so they are measured from the weakest candidate.
        weakest = np.sort(similarity)[-CANDIDATES:][0]
        scores: Scores = np.maximum(similarity - weakest + 1e-6, 0).astype(np.float32)
        return scores

    def _embed(self, texts: list[str]) -> npt.NDArray[np.float32]:
        """The prefixes `passage:` and `query:` are part of how E5 models were trained."""
        if self._model is None:
            self._model = load_model()
        vectors: npt.NDArray[np.float32] = self._model.encode(texts, normalize_embeddings=True)
        return vectors


def load_model() -> Any:
    from sentence_transformers import SentenceTransformer

    load = partial(SentenceTransformer, MODEL, revision=REVISION, device="cpu")
    try:
        return load(local_files_only=True)
    except OSError:  # First use: download it once.
        return load()
