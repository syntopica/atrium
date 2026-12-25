"""The form in which a registry record leaves this computer."""

from typing import Any

from atrium.sync.exported_record import ExportedRecord
from atrium.sync.redact_output import redact_output


def sent_record(job_key: str, record: dict[str, Any], project: str | None) -> ExportedRecord | None:
    """Return ``record`` redacted, or ``None`` when its output cannot be redacted safely.

    ``output_sha256`` stays behind: a hash of the unredacted text, beside the
    redacted one, lets a short secret be guessed offline.
    """
    output = redact_output(record["output"])
    if output is None:
        return None
    kept = {name: value for name, value in record.items() if name != "output_sha256"}
    return ExportedRecord(job_key, {**kept, "output": output}, project)
