"""Store and index one memory a hosted session asked to keep."""

import json
import sqlite3
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from atrium.ingest.record_identity import record_identity
from atrium.remember.build_remembered_record import build_remembered_record
from atrium.remember.remember_payload import remember_payload
from atrium.server.access_key import AccessKey
from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.hosted_refusal_error import HostedRefusalError
from atrium.server.index_pending import index_pending
from atrium.server.mark_pending import mark_pending
from atrium.server.publish_bytes_atomically import publish_bytes_atomically
from atrium.server.read_unwanted import read_unwanted
from atrium.server.resolve_project import resolve_project
from atrium.server.save_quota import SaveQuota
from atrium.sync.redact_output import redact_output
from atrium.synthesize.record_path import record_path
from atrium.synthesize.sync_record_file import sync_record_file
from atrium.synthesize.valid_record_json import valid_record_json

# Every later /sync/hosted answer carries the record, and redaction can grow it past the request.
_MAX_RECORD_BYTES = 1024 * 1024


def save_hosted_memory(  # noqa: PLR0913 -- server-scoped quota shared across hosted calls
    data: Path,
    connection: sqlite3.Connection,
    payload: Any,
    project: str,
    key: AccessKey,
    *,
    quota: SaveQuota | None = None,
) -> dict[str, Any]:
    """Return the receipt; a repeat keeps the first copy and its date.

    Raises:
        InvalidSynthesisError: the statement is not the four memory fields.
        HostedRefusalError: the project is unclear, or the owner keeps this statement out,
            or its record is over 1 MiB.
    """
    try:
        json.dumps(payload, ensure_ascii=False).encode()
    except UnicodeEncodeError as error:
        raise HostedRefusalError(
            "it holds text that cannot be stored (a lone surrogate)"
        ) from error
    # Redacted as a computer would send it, so a secret split over two fields is not stored.
    output = redact_output(remember_payload(payload))
    if output is None:
        raise HostedRefusalError("it holds a credential; write it again without the value")
    workspace = resolve_project(connection, project)
    authored_at = datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    writer = {"key": key.key_id, "name": key.name}
    record = build_remembered_record(output, workspace, [], authored_at, writer)
    del record["output_sha256"]
    content = json.dumps(record, ensure_ascii=False, sort_keys=True).encode()
    if len(content) > _MAX_RECORD_BYTES:
        raise HostedRefusalError("it is over 1 MiB once redacted; write a shorter one")
    conversation_id = record["conversation_id"]
    record_id = record_identity(f"synthesis/{conversation_id}", record["episode_id"])
    with hold_data_lock(data):
        forgotten, excluded, reviews = read_unwanted(data)
        if record_id in forgotten or conversation_id in excluded:
            raise HostedRefusalError("the owner had this statement forgotten")
        if reviews.get(record_id) == "withdraw":
            raise HostedRefusalError("the owner withdrew this statement")
        path = record_path(data / "synthesis", record["job_key"])
        existed = valid_record_json(path)
        fields = [output["title"], output["summary"], *output["facts"], *output["open_ends"]]
        size = sum(len(field.encode()) for field in fields)
        with quota.reserve(key.key_id, size) if quota and not existed else nullcontext():
            mark_pending(data, records=[record["job_key"]])
            if not existed:
                publish_bytes_atomically(data, path, content)
            else:
                sync_record_file(path)
        index_pending(data, connection)
    return {
        "record_id": record_id,
        "existed": existed,
        "project": workspace,
        "review": "waits for the owner's review",
    }
