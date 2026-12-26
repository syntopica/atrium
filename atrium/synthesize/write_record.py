"""The immutable write of one synthesis record."""

import json
import os
from pathlib import Path
from typing import Any

from atrium.forget.fsync_directory import fsync_directory
from atrium.synthesize.claim_fingerprint import claim_fingerprint
from atrium.synthesize.keep_divergent_claim import keep_divergent_claim
from atrium.synthesize.record_path import record_path
from atrium.synthesize.repair_record import repair_record
from atrium.synthesize.sync_record_file import sync_record_file
from atrium.synthesize.valid_record_json import valid_record_json
from atrium.synthesize.write_record_temporary import write_record_temporary


def write_record(registry: Path, job_key: str, record: dict[str, Any]) -> Path:
    """Write one record, atomically and durably, replacing only broken JSON.

    Records are immutable: the job key hashes every input and recipe field,
    so the same key must always hold the same content. A complete JSON file is
    left untouched rather than rewritten -- if two writers disagree about a
    key's content, the second claim is kept beside the registry and reported,
    never resolved by arrival order or timestamps.
    """
    path = record_path(registry, job_key)
    if not valid_record_json(path):
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temporary = write_record_temporary(path, record)
        try:
            # os.link fails when the destination exists, so the claim is atomic.
            # os.rename would replace it instead.
            os.link(temporary, path)
        except FileExistsError:
            repair_record(path, temporary)
        finally:
            temporary.unlink(missing_ok=True)
        # The folders themselves may be new.
        fsync_directory(registry)
        fsync_directory(registry.parent)
    sync_record_file(path)
    stored = json.loads(path.read_text(encoding="utf-8"))
    if claim_fingerprint(stored) != claim_fingerprint(record):
        keep_divergent_claim(registry, job_key, record)
    return path
