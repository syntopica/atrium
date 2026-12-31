"""Record a project decision from the current thread without reading a transcript."""

import json
import os
import sys
from pathlib import Path

from atrium.erase.read_erased import read_erased
from atrium.recall.project_workspace import project_workspace
from atrium.remember.require_selected_registry import require_selected_registry
from atrium.session.build_codex_record import build_codex_record
from atrium.session.record_receipt import record_receipt
from atrium.synthesize.has_record import has_record
from atrium.synthesize.write_record import write_record


def run_record_codex_cli(project: str, registry: Path) -> int:
    """Emit the stored redacted receipt so the archive can preserve the decision."""
    workspace = project_workspace(project)
    if workspace is None:
        print("record-codex requires a project repository", file=sys.stderr)
        return 2
    try:
        require_selected_registry(registry)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2
    try:
        record = build_codex_record(
            os.getenv("CODEX_THREAD_ID", ""), workspace, json.load(sys.stdin)
        )
    except ValueError:
        print("record-codex requires CODEX_THREAD_ID and valid synthesis JSON", file=sys.stderr)
        return 2
    if record["conversation_id"] in read_erased(registry.parent):
        print("record-codex refused an erased conversation", file=sys.stderr)
        return 2
    key = record["job_key"]
    existed = has_record(registry, key)
    path = write_record(registry, key, record)
    print(json.dumps(record_receipt(json.loads(path.read_text(encoding="utf-8")), existed)))
    return 0
