"""The workspace a request is scoped to, from a folder or an already resolved name."""

from pathlib import Path

from atrium.context.require_workspace import require_workspace


def scoped_workspace(project: str | Path | None, workspace: str | None) -> str | None:
    """Return ``workspace``, or the one of the folder ``project``.

    Raises:
        ValueError: both are given, or ``project`` is in no repository.
    """
    if project is None:
        return workspace
    if workspace is not None:
        raise ValueError("pass project or workspace, not both")
    return require_workspace(project)
