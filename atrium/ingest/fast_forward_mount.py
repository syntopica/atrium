"""Update an idle shared repository without resetting edits or creating commits."""

import os
import subprocess
import time
from pathlib import Path


def fast_forward_mount(mount: Path) -> str | None:
    """Return a short warning on failure and leave the on-disk checkout available."""
    deadline = time.monotonic() + 60
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(name, None)

    def git(*args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(mount), *args],
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=True,
            text=True,
            timeout=max(0.01, deadline - time.monotonic()),
        )
        return result.stdout.strip()

    reason = "unavailable repository"
    try:
        folder = Path(git("rev-parse", "--absolute-git-dir"))
        markers = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "rebase-apply", "rebase-merge", "index.lock")
        if any((folder / marker).exists() for marker in markers):
            return "repository busy"
        reason = "detached HEAD or no upstream"
        git("symbolic-ref", "--quiet", "HEAD")
        git("rev-parse", "--verify", "@{upstream}")
        reason = "fetch failed"
        git("fetch", "--quiet", "--no-recurse-submodules")
        reason = "fast-forward refused"
        git("merge", "--ff-only", "--no-autostash", "--quiet", "@{upstream}")
    except subprocess.TimeoutExpired:
        return "timeout"
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return reason
    return None
