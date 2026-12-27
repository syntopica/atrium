"""The `atrium file-context` command: what this project concluded about one file."""

import json
import sys
from pathlib import Path

from atrium.hosted.hosted_file_episodes import hosted_file_episodes
from atrium.recall.file_phrase import file_phrase
from atrium.recall.project_workspace import project_workspace
from atrium.recall.rendered_file_episodes import rendered_file_episodes
from atrium.recall.repository_root import repository_root
from atrium.store.open_admitted_store import open_admitted_store
from atrium.sync.sync_error import SyncError


def run_file_context_cli(index: Path, path: Path, limit: int) -> int:
    """Print JSON with the episodes naming ``path``; empty outside a project.

    The file is resolved against its own repository, so the answer is the
    project's memory of the file whatever directory the caller stands in. An
    episode a later statement replaced carries the mark, as in context.
    """
    resolved = path.expanduser().resolve()
    root = repository_root(resolved.parent)
    workspace = project_workspace(resolved.parent)
    file = resolved.relative_to(root).as_posix() if root is not None and workspace else None
    phrase = file_phrase(file) if file is not None else None
    episodes = []
    if phrase is not None and workspace is not None and file is not None:
        found = None
        try:
            found = hosted_file_episodes(index.parent, workspace, file, limit)
        except SyncError as error:
            print(f"atrium: answering from this computer: {error}", file=sys.stderr)
        if found is None:
            if not index.exists():
                print(f"no index at {index}; run `atrium ingest` first", file=sys.stderr)
                return 1
            connection = open_admitted_store(index)
            try:
                found = rendered_file_episodes(connection, workspace, phrase, limit)
            finally:
                connection.close()
        episodes = found
    print(json.dumps({"workspace": workspace, "phrase": phrase, "episodes": episodes}))
    return 0
