"""Write registry records and index them with the real ingests."""

import json

from atrium.commands.run_ingest import run_ingest
from atrium.commands.run_ingest_synthesis import run_ingest_synthesis
from atrium.synthesize.write_record import write_record


def build_export_index(state, tmp_path, records, conversations=()):
    """Write the registry records and index them with the real ingests."""
    for record in records:
        write_record(state / "synthesis", record["job_key"], record)
    index = state / "index.sqlite3"
    if conversations:
        archive = tmp_path / "archive.jsonl"
        lines = [
            json.dumps({"kind": "rocket-agents-conversation-export", "records": len(conversations)})
        ]
        lines += [json.dumps(c) for c in conversations]
        archive.write_text("\n".join(lines) + "\n", encoding="utf-8")
        run_ingest(index, archive)
    run_ingest_synthesis(index)
    return index
