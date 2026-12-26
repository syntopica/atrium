"""Project names recoverable from a worktree layout even after its removal."""

import re
from pathlib import Path

from atrium.recall.linked_checkout import linked_checkout


def worktree_project(workspace: str, home: Path | None = None) -> str:
    """Fold external worktrees into their repository, preserving ordinary workspaces."""
    external = re.fullmatch(
        r"\[HOME\]/(orca/workspaces/([^/]+)/[^/]+|\.codex/worktrees/[^/]+/([^/]+))(?:/.*)?",
        workspace,
    )
    if external:
        if home and not {".", ".."}.intersection(external[1].split("/")):
            checkout = linked_checkout(home / external[1])
            if checkout:
                if checkout.is_relative_to(home):
                    return f"[HOME]/{checkout.relative_to(home)}"
                return str(checkout)
        # Archived branches may no longer exist. Both launchers use the
        # project directory's basename and the default projects root.
        return "[HOME]/p/" + (external[2] or external[3])
    return re.sub(r"(?<=[^/])\.worktrees/[^/]+(?:/.*)?$", "", workspace)
