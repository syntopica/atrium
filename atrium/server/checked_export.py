"""A sent record as the server may store it."""

from atrium.server.access_key import AccessKey
from atrium.server.valid_record import valid_record
from atrium.sync.exported_record import ExportedRecord
from atrium.sync.verified_hosted_record import verified_hosted_record


def checked_export(sent: ExportedRecord, key: AccessKey) -> ExportedRecord | None:
    """Return ``sent``, a hosted record from the source built again, or ``None`` if invalid."""
    if not valid_record(sent):
        return None
    if "writer" not in sent.record or not key.source:
        return sent
    # A hosted memory comes back only as the server itself would have built it.
    try:
        record = verified_hosted_record(sent.record)
    except ValueError:
        return None
    return ExportedRecord(sent.job_key, record, record["workspace"])
