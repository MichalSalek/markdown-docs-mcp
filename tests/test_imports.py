"""The server and the measurement work without the libraries of the extra `vectors`."""

import subprocess
import sys

HEAVY = ("torch", "transformers", "sentence_transformers")


def test_the_service_loads_no_heavy_library() -> None:
    code = "import sys, markdown_docs.server, markdown_docs.evaluation, markdown_docs.vectors; print(*sys.modules)"
    loaded = subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True).stdout
    assert [name for name in loaded.split() if name.startswith(HEAVY)] == []
