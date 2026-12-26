"""Rehearse the publication check against local synthetic push ranges."""

import os
import subprocess
from pathlib import Path

import pytest

from hooks.private_names.check_push import check_push


@pytest.mark.parametrize(
    ("name", "message", "body", "reason"),
    [
        ("task.json", "clean", "hidden-123", "added lines"),
        ("task.json", "hidden-123", "clean", "messages"),
        ("hidden-123.json", "clean", "clean", "paths"),
        ("task.json", "clean", "clean", ""),
    ],
)
def test_private_push(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, message: str, body: str, reason: str
) -> None:
    monkeypatch.chdir(tmp_path)
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(key, raising=False)
    patterns = tmp_path / "patterns"
    monkeypatch.setenv("SYNTOPICA_PERSONAL_DATA_PATTERNS", str(patterns))
    with pytest.raises(ValueError, match="unreadable"):
        check_push([])
    patterns.write_text("# empty\n")
    with pytest.raises(ValueError, match="no patterns"):
        check_push([])
    patterns.write_text("invalid[")
    with pytest.raises(ValueError, match="invalid"):
        check_push([])
    patterns.write_text(r"HIDDEN-\d+")
    git = [
        "git",
        "-c",
        "user.name=Tester",
        "-c",
        "user.email=test@example.invalid",
        "-c",
        "core.hooksPath=" + os.devnull,
        "-c",
        "commit.gpgSign=false",
    ]
    subprocess.run([*git, "init", "-q", "-b", "main"], check=True)
    subprocess.run([*git, "commit", "--allow-empty", "-qm", "base"], check=True)
    old = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    task = tmp_path / ".tadu" / "open" / name
    task.parent.mkdir(parents=True)
    task.write_text(body)
    subprocess.run([*git, "add", ".tadu"], check=True)
    subprocess.run([*git, "commit", "-qm", message], check=True)
    # A clean final tree does not undo the publication of a previous commit.
    subprocess.run([*git, "rm", "-q", str(task)], check=True)
    subprocess.run([*git, "commit", "-qm", "clean"], check=True)
    new = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    line = f"refs/heads/main {new} refs/heads/main {old}"
    if reason:
        with pytest.raises(ValueError, match=reason) as exc:
            check_push([line])
        assert "hidden-123" not in str(exc.value)
    else:
        check_push([line])
