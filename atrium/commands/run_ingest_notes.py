"""The `ingest-notes` handler of the atrium CLI."""

import sys
from pathlib import Path

from atrium.ingest.admission_tally import AdmissionTally
from atrium.ingest.ingest_note_stream import ingest_note_stream
from atrium.ingest.read_notes import read_notes
from atrium.store.open_store import open_store


def run_ingest_notes(  # noqa: PLR0913 -- the CLI surface: each argument is one flag
    index: Path,
    root: Path,
    provider: str,
    exclude: tuple[str, ...],
    *,
    sweep: bool = True,
    role: str = "note",
) -> int:
    """Index a notes tree, same transactional and sweep contract as `run_ingest`.

    ``role`` carries the origin mark: "note" for the user's own curated text,
    "source" for saved third-party content that must never be embedded or
    injected, only searched on request.
    """
    connection = open_store(index)
    tally = AdmissionTally()
    try:
        with connection:
            files, total, unchanged, removed = ingest_note_stream(
                connection,
                provider,
                read_notes(root, exclude, tally),
                role=role,
                sweep=sweep,
            )
    except ValueError as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    finally:
        connection.close()
    if files:
        tally.admitted[role] = files
    swept = f", {removed} absent removed" if removed else ""
    skipped = f", {unchanged} notes unchanged" if unchanged else ""
    print(f"  {files} notes -> {total} records written at {index}{skipped}{swept}")
    for label, counts in (("admitted", tally.admitted), ("rejected", tally.rejected)):
        if counts:
            ranked = sorted(counts.items(), key=lambda item: -item[1])
            plural = " files" if label == "rejected" else ""
            print(f"  {label}: " + ", ".join(f"{count:,} {name}{plural}" for name, count in ranked))
    return 0
