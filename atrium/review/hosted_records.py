"""The hosted memories this computer holds."""

from pathlib import Path
from typing import Any

from atrium.forget.forget_ledger_file import forget_ledger_file
from atrium.forget.forgotten_ids import forgotten_ids
from atrium.ingest.record_identity import record_identity
from atrium.synthesize.read_records import read_records


def hosted_records(registry: Path) -> dict[str, dict[str, Any]]:
    """Return record id to registry record, forgotten ones left out, oldest first."""
    forgotten = forgotten_ids(forget_ledger_file())
    hosted = {
        record_identity(f"synthesis/{r['conversation_id']}", r["episode_id"]): r
        for r in read_records(registry)
        if "writer" in r
    }
    return {
        record_id: record
        for record_id, record in sorted(hosted.items(), key=lambda item: item[1]["authored_at"])
        if record_id not in forgotten
    }
