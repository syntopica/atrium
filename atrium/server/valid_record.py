"""Whether a received record can be stored and indexed."""

import json

from atrium.server.valid_job_key import valid_job_key
from atrium.sync.exported_record import ExportedRecord


def valid_record(exported: ExportedRecord) -> bool:
    """Check the job key and the type of every field the server reads."""
    record, project = exported.record, exported.project
    output = record.get("output") if isinstance(record, dict) else None
    if not isinstance(record, dict) or not isinstance(output, dict):
        return False
    ids = [record.get("conversation_id"), record.get("episode_id")]
    texts = [project, record.get("authored_at"), output.get("title"), output.get("summary")]
    lists = [output.get("facts"), output.get("open_ends"), record.get("supersedes")]
    shaped = (
        valid_job_key(exported.job_key)
        and record.get("job_key") == exported.job_key
        and all(isinstance(v, str) and v.isprintable() and 0 < len(v) <= 512 for v in ids)  # noqa: PLR2004
        and all(v is None or isinstance(v, str) for v in texts)
        and all(
            v is None or (isinstance(v, list) and all(isinstance(i, str) for i in v)) for v in lists
        )
        and isinstance(record.get("model_requested", ""), str)
    )
    if not shaped:
        return False
    try:
        json.dumps([record, project], ensure_ascii=False).encode()
    except (ValueError, RecursionError):  # a lone surrogate is a ValueError
        return False
    return True
