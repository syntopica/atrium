"""Keep the claim that lost its job key, where an erasure still finds it."""

import hashlib
import logging
import os
from pathlib import Path
from typing import Any

from atrium.forget.fsync_directory import fsync_directory
from atrium.synthesize.claim_fingerprint import claim_fingerprint
from atrium.synthesize.write_record_temporary import write_record_temporary


def keep_divergent_claim(registry: Path, job_key: str, record: dict[str, Any]) -> Path:
    """Store ``record`` under ``records.divergent`` once per distinct claim, and report it.

    The folder matches ``records*``, the pattern an erasure scrubs; nothing
    ingests or syncs it.
    """
    digest = hashlib.sha256(claim_fingerprint(record).encode()).hexdigest()[:16]
    path = registry / "records.divergent" / f"{job_key}.{digest}.json"
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = write_record_temporary(path, record)
    try:
        os.link(temporary, path)
    except FileExistsError:
        pass
    finally:
        temporary.unlink(missing_ok=True)
    fsync_directory(path.parent)
    fsync_directory(registry)
    logging.getLogger(__name__).warning(
        "job key %s already holds a different claim; the new one is kept in %s", job_key, path
    )
    return path
