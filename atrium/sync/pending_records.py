"""The records a pass has to send, read and redacted one at a time."""

import json
import sys
import time
from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path

from atrium.ledger.read_record_file import read_record_file
from atrium.sync.exported_record import ExportedRecord
from atrium.sync.record_digest import record_digest
from atrium.sync.record_stamp import record_stamp
from atrium.sync.redact_output import redact_output
from atrium.sync.sync_state import SyncState
from atrium.synthesize.record_path import record_path


def pending_records(  # noqa: PLR0913 -- one pass's inputs
    rows: list[tuple[str, str | None]],
    registry: Path,
    state: SyncState,
    fingerprint: str,
    *,
    source: bool,
    full: bool,
    limit: int | None,
) -> Iterator[tuple[str, bytes]]:
    """Yield job key and encoded body of each unsettled record, and note its digest.

    An equal stamp answers for a settled record without opening it. ``full``
    ignores the stamps. ``limit`` ends the pass after that many records.
    """
    queued = 0
    reported = time.monotonic()
    for checked, (job_key, project) in enumerate(rows):
        if limit is not None and queued >= limit:
            return
        if time.monotonic() - reported >= 10:  # noqa: PLR2004 -- seconds between progress lines
            print(f"sync: {checked} of {len(rows)} records checked", file=sys.stderr)
            reported = time.monotonic()
        state.save_if_due()
        path = record_path(registry, job_key)
        try:
            stamp = record_stamp(path.stat(), project, fingerprint)
        except OSError:
            state.records.pop(job_key, None)
            continue
        old = state.records.get(job_key)
        settled = old and (old[2] is True or (old[2] == "writer" and not source))
        if old and settled and old[0] == stamp and not full:
            continue
        record = read_record_file(path)
        if record is None or not isinstance(record.get("output"), dict):
            state.records.pop(job_key, None)
            continue
        if "writer" in record and not source:
            state.records[job_key] = [stamp, None, "writer"]
            continue
        output = redact_output(record["output"])
        if output is None:
            state.records[job_key] = [stamp, "", True]
            continue
        record["output"] = output
        exported = ExportedRecord(job_key, record, project)
        digest = record_digest(exported)
        done = old is not None and old[1] == digest and old[2] is True
        state.records[job_key] = [stamp, digest, done]
        if not done:
            queued += 1
            yield job_key, json.dumps(asdict(exported)).encode()
