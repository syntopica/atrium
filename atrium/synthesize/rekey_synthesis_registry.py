"""Re-key a whole synthesis registry onto the schema 2 event id rule."""

import json
from pathlib import Path
from typing import Any

from atrium.synthesize.apply_rekey_moves import apply_rekey_moves
from atrium.synthesize.hold_rekey_lock import hold_rekey_lock
from atrium.synthesize.rekey_synthesis_record import rekey_synthesis_record


def rekey_synthesis_registry(registry: Path, *, apply: bool = False) -> dict[str, Any]:
    """Rewrite every record whose member event ids predate schema 2.

    Rocket Agents re-keyed archive event ids, and an episode's identity is a
    hash of its member ids. Left alone, every conversation whose archived
    record is upgraded would look like a new episode: `synthesize` would pay
    the model for output this registry already holds, and `ingest-synthesis`
    would index both generations of it. The new ids are a pure function of the
    old ones, so nothing has to be produced again -- only renamed.

    Forget and review decisions and ``supersedes`` follow the record to its new
    identity, see ``apply_rekey_moves``.

    A record moves to a new file because the job key is its name. The old file
    is removed only after the new one exists, so an interrupted pass leaves
    both rather than neither; the re-key is idempotent, so repeating it settles
    that. A record whose new name is already taken by different content is left
    alone and reported: the registry surfaces divergence rather than resolving
    it by arrival order.

    A write pass copies `records/` aside before its first write, and only if it
    has one to make. Renaming is one-way -- a job key is a hash and the old
    identity cannot be recovered from the new one -- and a pass run before the
    archive is upgraded renames every record onto ids the archive does not
    carry yet. The backup is what makes that mistake survivable; a re-run with
    nothing left to do writes neither records nor a second copy of them.
    """
    already = 0
    moves = []
    with hold_rekey_lock(registry):
        for path in sorted((registry / "records").glob("*.json")):
            record = json.loads(path.read_text(encoding="utf-8"))
            rekeyed = rekey_synthesis_record(record)
            # Current schema and session-cut records come back unchanged.
            if rekeyed is record:
                already += 1
                continue
            moves.append((path, record, rekeyed))
        report = apply_rekey_moves(registry, moves, apply=apply)
    return {**report, "already": already, "applied": apply}
