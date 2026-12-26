"""Find the checkout a linked Git worktree shares its repository with."""

from pathlib import Path


def linked_checkout(root: Path) -> Path | None:
    """Follow a worktree pointer only when its Git metadata points back at this tree."""
    marker = root / ".git"
    try:
        if not marker.is_file() or marker.is_symlink():
            return None
        pointer = marker.read_text().rstrip("\r\n")
        if not pointer.startswith("gitdir: "):
            return None
        gitdir = (root / pointer.removeprefix("gitdir: ")).resolve(strict=True)
        if gitdir.parent.name != "worktrees" or gitdir.parent.parent.name != ".git":
            return None
        backlink = (gitdir / "gitdir").read_text().rstrip("\r\n")
        if (gitdir / backlink).resolve(strict=True) != marker:
            return None
        return gitdir.parent.parent.parent
    except (OSError, RuntimeError, UnicodeError, ValueError):
        return None
