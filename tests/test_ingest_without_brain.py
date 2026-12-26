"""Markdown is read directly: no Brain package is needed to index or retrieve it."""

import subprocess
import sys
from pathlib import Path

_SCRIPT = """
import sys

class Refuse:
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in {"brain", "syntopica", "syntopica_brain"}:
            raise AssertionError("imported " + name)

sys.meta_path.insert(0, Refuse())
from atrium.cli import main

index, notes = sys.argv[1:]
assert main(["--index", index, "ingest-notes", notes]) == 0
from atrium.context.context_from_index import context_from_index
from pathlib import Path

answer = context_from_index(Path(index), "sentinel", lane="words", state=Path(index).parent)
assert [item["note_path"] for item in answer["evidence"]] == ["one.md"]
"""


def test_ingest_and_context_import_no_brain_package(tmp_path):
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "one.md").write_text("# One\n\nA sentinel note.\n")
    done = subprocess.run(
        [sys.executable, "-c", _SCRIPT, str(tmp_path / "index.sqlite3"), str(tmp_path / "notes")],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
        cwd=Path(__file__).resolve().parents[1],
        env={"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "ATRIUM_STATE": str(tmp_path)},
    )
    assert done.returncode == 0, done.stderr
