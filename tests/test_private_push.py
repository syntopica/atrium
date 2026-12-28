"""Rehearse the publication check against local synthetic push ranges."""

import os
import struct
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
        ("shot.png", "clean", "hidden-123", "PNG"),
        ("hidden-123.png", "clean", "clean", "paths"),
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


def test_a_new_ref_is_checked_for_what_the_destination_lacks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(key, raising=False)
    patterns = tmp_path / "patterns"
    patterns.write_text(r"HIDDEN-\d+")
    monkeypatch.setenv("SYNTOPICA_PERSONAL_DATA_PATTERNS", str(patterns))
    git = ["git", "-c", "user.name=Tester", "-c", "user.email=test@example.invalid"]
    git += ["-c", "core.hooksPath=" + os.devnull, "-c", "commit.gpgSign=false"]

    def new_ref(message: str) -> str:
        subprocess.run([*git, "commit", "--allow-empty", "-qm", message], check=True)
        tip = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        return f"refs/heads/topic {tip} refs/heads/topic {'0' * 40}"

    origin, other = str(tmp_path / "origin.git"), str(tmp_path / "other.git")
    for bare in (origin, other):
        subprocess.run([*git, "init", "-q", "--bare", bare], check=True)
    subprocess.run([*git, "init", "-q", "-b", "main"], check=True)
    published = new_ref("hidden-123")
    subprocess.run([*git, "push", "-q", origin, "main"], check=True)
    check_push([published], origin)
    check_push([new_ref("clean")], origin)
    # A tracking ref left from before the remote changed its URL proves nothing.
    subprocess.run([*git, "update-ref", "refs/remotes/origin/main", "HEAD"], check=True)
    for url in ("", other, str(tmp_path / "missing.git")):
        with pytest.raises(ValueError, match="messages"):
            check_push([published], url)
    with pytest.raises(ValueError, match="messages"):
        check_push([new_ref("hidden-456")], origin)


def test_an_annotated_tag_message_is_checked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(key, raising=False)
    patterns = tmp_path / "patterns"
    patterns.write_text(r"HIDDEN-\d+")
    monkeypatch.setenv("SYNTOPICA_PERSONAL_DATA_PATTERNS", str(patterns))
    git = ["git", "-c", "user.name=Tester", "-c", "user.email=test@example.invalid"]
    git += ["-c", "core.hooksPath=" + os.devnull, "-c", "commit.gpgSign=false"]
    git += ["-c", "tag.gpgSign=false"]
    subprocess.run([*git, "init", "-q", "-b", "main"], check=True)
    subprocess.run([*git, "commit", "--allow-empty", "-qm", "clean"], check=True)

    def new_tag(name: str, message: str, target: str) -> str:
        subprocess.run([*git, "tag", "-a", "-m", message, name, target], check=True)
        tip = subprocess.check_output([*git, "rev-parse", name], text=True).strip()
        return f"refs/tags/{name} {tip} refs/tags/{name} {'0' * 40}"

    check_push([new_tag("v1", "clean", "HEAD")])
    for line in (new_tag("v2", "hidden-123", "HEAD"), new_tag("v3", "clean", "v2")):
        with pytest.raises(ValueError, match="tag messages"):
            check_push([line])


def test_a_png_in_an_intermediate_commit_may_hold_pixels_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(key, raising=False)
    patterns = tmp_path / "patterns"
    patterns.write_text(r"HIDDEN-\d+")
    monkeypatch.setenv("SYNTOPICA_PERSONAL_DATA_PATTERNS", str(patterns))
    git = ["git", "-c", "user.name=Tester", "-c", "user.email=test@example.invalid"]
    git += ["-c", "core.hooksPath=" + os.devnull, "-c", "commit.gpgSign=false"]
    subprocess.run([*git, "init", "-q", "-b", "main"], check=True)
    subprocess.run([*git, "commit", "--allow-empty", "-qm", "base"], check=True)

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I4s", len(body), kind) + body + b"\0\0\0\0"

    def added_and_removed(content: bytes) -> str:
        old = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        (tmp_path / "shot.PNG").write_bytes(content)
        subprocess.run([*git, "add", "shot.PNG"], check=True)
        subprocess.run([*git, "commit", "-qm", "add"], check=True)
        subprocess.run([*git, "rm", "-q", "shot.PNG"], check=True)
        subprocess.run([*git, "commit", "-qm", "remove"], check=True)
        new = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        return f"refs/heads/main {new} refs/heads/main {old}"

    head = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", b"0" * 13)
    check_push([added_and_removed(head + chunk(b"IEND", b""))])
    for content in (
        head + chunk(b"tEXt", b"note\0x") + chunk(b"IEND", b""),
        head + chunk(b"IEND", b"") + b"trailing",
    ):
        with pytest.raises(ValueError, match="PNG"):
            check_push([added_and_removed(content)])
