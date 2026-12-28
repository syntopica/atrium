"""The scheduled export reads only the clients the instance selected."""

import os
import subprocess
from pathlib import Path

import pytest


def _refresh(tmp_path: Path, selection: str | None) -> tuple[int, str]:
    if selection is not None:
        (tmp_path / ".config").mkdir()
        (tmp_path / ".config/refresh-sources").write_text(selection)
    stub = tmp_path / "pnpm"
    # Records the export arguments, then stops the pass there.
    stub.write_text(f'#!/bin/sh\necho "$*" >"{tmp_path}/ran"\nexit 42\n')
    stub.chmod(0o700)
    env = {
        **os.environ,
        "PATH": f"{tmp_path}:/bin:/usr/bin",
        "SYNTOPICA_DATA": str(tmp_path),
        "SCRIBE_CHECKOUT": str(tmp_path),
        "MIN_INTERVAL": "0",
    }
    script = Path(__file__).parents[1] / "bin/atrium-refresh"
    status = subprocess.run(["sh", str(script)], env=env, check=False, timeout=20).returncode
    ran = tmp_path / "ran"
    return status, ran.read_text() if ran.exists() else ""


@pytest.mark.parametrize(
    "selection", ["claude-code,codex\n", "# mine\nclaude-code\n\ncodex", "claude-code codex\r\n"]
)
def test_the_selected_clients_reach_the_export(tmp_path, selection):
    _status, arguments = _refresh(tmp_path, selection)

    assert arguments.split("--source ")[1].strip().strip(",") == "claude-code,codex"


def test_no_selection_exports_every_client(tmp_path):
    _status, arguments = _refresh(tmp_path, None)

    assert "conversations:export" in arguments
    assert "--source" not in arguments


@pytest.mark.parametrize("selection", ["", "# nothing chosen\n", " ,\n"])
def test_an_empty_selection_exports_nothing(tmp_path, selection):
    status, arguments = _refresh(tmp_path, selection)

    assert status != 0
    assert arguments == ""
