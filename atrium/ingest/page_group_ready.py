"""Avoid sweeping an absent or incomplete mount."""

import sys

from atrium.ingest.fast_forward_mount import fast_forward_mount
from atrium.ingest.page_group import PageGroup


def page_group_ready(group: PageGroup, *, pull: bool, outcomes: dict[str, str | None]) -> bool:
    """Warn on a stale checkout and refuse groups with missing or redirected trees."""
    repo = group.repository
    if group.provider != "brain":
        if not (repo / ".git").exists() or repo.resolve() != repo:
            print(
                f"shared brain {repo.name}: directory missing or not a repository", file=sys.stderr
            )
            return False
        if pull:
            outcomes[group.provider] = reason = fast_forward_mount(repo)
            if reason:
                print(f"shared brain {repo.name}: pull skipped: {reason}", file=sys.stderr)
    for root in group.directories:
        if not root.is_dir() or root.resolve() != root:
            print(f"{group.provider}: directory missing or redirected: {root}", file=sys.stderr)
            return False
    return True
