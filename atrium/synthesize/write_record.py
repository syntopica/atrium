"""The immutable write of one synthesis record."""

import json
import os
import threading
from pathlib import Path
from typing import Any

from atrium.synthesize.record_path import record_path
from atrium.synthesize.repair_record import repair_record
from atrium.synthesize.valid_record_json import valid_record_json


def write_record(registry: Path, job_key: str, record: dict[str, Any]) -> Path:
    """Write one record, atomically, replacing only broken JSON.

    Records are immutable: the job key hashes every input and recipe field,
    so the same key must always hold the same content. A complete JSON file is
    left untouched rather than rewritten -- if two machines ever disagree
    about a key's content, that is a divergence to surface, not to overwrite
    (never resolved by timestamps).
    """
    path = record_path(registry, job_key)
    if valid_record_json(path):
        return path
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # The temporary name carries the thread id as well as the pid: a pass runs
    # its conversations in a thread pool, so a pid alone lets two threads share
    # one scratch file and interleave their writes.
    temporary = path.with_suffix(f".tmp-{os.getpid()}-{threading.get_ident()}")
    temporary.write_text(json.dumps(record, ensure_ascii=False, sort_keys=True, indent=1))
    temporary.chmod(0o600)
    try:
        # os.link fails when the destination exists, so the claim is atomic.
        # os.rename would replace it instead, silently resolving by arrival
        # order the divergence this registry exists to surface.
        os.link(temporary, path)
    except FileExistsError:
        repair_record(path, temporary)
    finally:
        temporary.unlink(missing_ok=True)
    return path
