"""The one place that decides where the review ledger lives."""

import os
from collections.abc import Mapping
from pathlib import Path

from atrium.state.instance_directory import instance_directory
from atrium.state.read_section_path import read_section_path


def review_ledger_file(environ: Mapping[str, str] | None = None, cwd: Path | None = None) -> Path:
    """Resolve the ledger file exactly as ``forget_ledger_file`` does, in section ``review``.

    The decisions are policy, not derived state: rebuilding the index must not
    lose them, and ``ATRIUM_STATE`` names a second index with a ledger of its own.
    """
    env = os.environ if environ is None else environ
    explicit = env.get("ATRIUM_STATE")
    if explicit:
        return Path(explicit).expanduser().resolve() / "review" / "ledger.jsonl"
    data = instance_directory(env, cwd)
    if data is not None:
        return read_section_path(data, "review", "review") / "ledger.jsonl"
    return Path.home() / ".atrium" / "review" / "ledger.jsonl"
