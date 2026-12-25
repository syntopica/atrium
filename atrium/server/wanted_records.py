"""Which of a computer's records the server should be sent."""

from pathlib import Path

from atrium.ingest.record_identity import record_identity
from atrium.ledger.read_record_file import read_record_file
from atrium.server.access_key import AccessKey
from atrium.server.may_replace import may_replace
from atrium.server.read_unwanted import read_unwanted
from atrium.server.valid_job_key import valid_job_key
from atrium.sync.exported_record import ExportedRecord
from atrium.sync.record_digest import record_digest
from atrium.synthesize.record_path import record_path


def wanted_records(data: Path, digests: dict[str, str], key: AccessKey) -> list[str]:
    """Return the keys that are missing, or differ and ``key`` could replace."""
    forgotten, excluded = read_unwanted(data)
    wanted = []
    for job_key, digest in digests.items():
        if not valid_job_key(job_key):
            continue
        stored = read_record_file(record_path(data / "synthesis", job_key))
        if stored is not None:
            conversation_id = stored.get("conversation_id")
            record_id = record_identity(
                f"synthesis/{conversation_id}", stored.get("episode_id", "")
            )
            if record_id in forgotten or conversation_id in excluded:
                continue
            held = ExportedRecord(job_key, stored, stored.get("workspace"))
            # The source is asked for what another key sent, to take it over.
            settled = record_digest(held) == digest and stored.get("received_from") == key.key_id
            if settled or not may_replace(stored, key):
                continue
        wanted.append(job_key)
    return wanted
