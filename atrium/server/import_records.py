"""Store the records a computer sent, then index their conversations."""

import json
import sqlite3
from pathlib import Path

from atrium.ingest.record_identity import record_identity
from atrium.server.access_key import AccessKey
from atrium.server.checked_export import checked_export
from atrium.server.hold_data_lock import hold_data_lock
from atrium.server.index_pending import index_pending
from atrium.server.mark_pending import mark_pending
from atrium.server.may_replace import may_replace
from atrium.server.publish_bytes_atomically import publish_bytes_atomically
from atrium.server.read_replaceable_record import read_replaceable_record
from atrium.server.read_unwanted import read_unwanted
from atrium.server.source_key_ids import source_key_ids
from atrium.server.valid_job_key import valid_job_key
from atrium.sync.exported_record import ExportedRecord
from atrium.sync.record_digest import record_digest
from atrium.synthesize.record_path import record_path


def import_records(
    data: Path,
    connection: sqlite3.Connection,
    records: list[ExportedRecord],
    key: AccessKey,
    stored_ids: list[str] | None = None,
) -> dict[str, str]:
    """Return one status per job key: stored, held, forgotten, excluded or invalid.

    ``held`` changes no file: the server has this record already, or has another
    one that ``key`` may not replace. Its conversation is indexed all the same.
    """
    results: dict[str, str] = {}
    with hold_data_lock(data):
        mark_pending(data, records=[r.job_key for r in records if valid_job_key(r.job_key)])
        forgotten, excluded, _ = read_unwanted(data)
        sources = source_key_ids(data)
        for sent in records:
            name = sent.job_key if valid_job_key(sent.job_key) else ""
            exported = checked_export(sent, key)
            if exported is None:
                results.setdefault(name, "invalid")
                continue
            record = exported.record
            identity = (record["conversation_id"], record["episode_id"])
            if record_identity(f"synthesis/{identity[0]}", identity[1]) in forgotten:
                results[name] = "forgotten"
                continue
            if identity[0] in excluded:
                results[name] = "excluded"
                continue
            path = record_path(data / "synthesis", name)
            stored = read_replaceable_record(path)
            if stored is not None and record_digest(
                ExportedRecord(name, stored, stored.get("workspace"))
            ) == record_digest(exported):
                # The source takes over what no source key, present or revoked, sent.
                owner = stored.get("received_from")
                if may_replace(stored, key) and owner != key.key_id and owner not in sources:
                    document = {**stored, "received_from": key.key_id}
                    content = json.dumps(document, ensure_ascii=False, sort_keys=True).encode()
                    publish_bytes_atomically(data, path, content)
                results[name] = "held"
                continue
            # A server set up again gets hosted memories back from the source alone.
            if "writer" in record and not key.source:
                results.setdefault(name, "invalid")
                continue
            if stored is not None:
                moved = (stored.get("conversation_id"), stored.get("episode_id")) != identity
                # For every other key a job key names one episode for good.
                if moved and (not key.source or "writer" in stored):
                    results.setdefault(name, "invalid")
                    continue
                if not may_replace(stored, key):
                    results[name] = "held"
                    continue
                if moved:
                    mark_pending(data, conversations=[stored["conversation_id"]])
            document = {**record, "workspace": exported.project, "received_from": key.key_id}
            content = json.dumps(document, ensure_ascii=False, sort_keys=True).encode()
            publish_bytes_atomically(data, path, content)
            results[name] = "stored"
            if stored_ids is not None:
                stored_ids.append(record_identity(f"synthesis/{identity[0]}", identity[1]))
        index_pending(data, connection)
    return results
