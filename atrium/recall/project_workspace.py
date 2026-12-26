"""The canonical workspace prefix identifying one project."""

import re
from pathlib import Path

from atrium.recall.linked_checkout import linked_checkout
from atrium.recall.repository_root import repository_root
from atrium.recall.worktree_project import worktree_project

# The exporter redacts the user's home directory before anything is indexed, so
# a live cwd has to be written the same way before it can match a stored path.
_HOME = "[HOME]"

# Layout fallback for nested branches whose Git metadata disappeared.
_WORKTREE = re.compile(r"/(?:\.claude/worktrees|\.worktrees)/[^/]+(?:/.*)?$")


def project_workspace(cwd: str | Path, home: str | Path | None = None) -> str | None:
    """Return the stored-workspace prefix for the project containing ``cwd``.

    A session opened in `p/wide-project/apps/web` is working on wide-project and
    must recall wide-project, so the answer is the project root, not the cwd.
    The root is the nearest enclosing directory holding a `.git` -- the same
    boundary the person is working inside. Callers match that prefix and
    everything under it, so a session at the root and a session three
    directories down share one memory.

    Returns ``None`` when there is no project to name: a path outside any
    repository has no boundary to recall within, and answering with the bare
    path would either match nothing or, for a root path, match everything.
    """
    home = Path(home).expanduser().resolve() if home is not None else Path.home().resolve()
    # Resolved, not merely expanded. `--project .` is the natural way to ask
    # about the project you are standing in, and an unresolved `.` compares
    # against nothing; a symlinked checkout would likewise miss every record
    # stored under its real path.
    try:
        path = Path(cwd).expanduser().resolve()
    except OSError:
        return None
    root = repository_root(path)
    if root is None:
        return None
    root = linked_checkout(root) or root
    if root == home:
        # The home directory itself is not a project. Answering `[HOME]` would
        # make its prefix match every path the exporter ever redacted.
        return None
    try:
        text = f"{_HOME}/{root.relative_to(home)}"
    except ValueError:
        text = str(root)
    text = _WORKTREE.sub("", worktree_project(text)).rstrip("/")
    return text if text and text != _HOME else None
