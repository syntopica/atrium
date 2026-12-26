"""Preview or reconcile a complete group of configured page directories."""

from argparse import Namespace
from pathlib import Path

from atrium.ingest.admission_tally import AdmissionTally
from atrium.ingest.ingest_note_stream import ingest_note_stream
from atrium.ingest.page_group import PageGroup
from atrium.ingest.read_page_group import read_page_group
from atrium.store.open_store import open_store


def refresh_page_group(
    group: PageGroup,
    data: Path,
    args: Namespace,
    previous: set[str],
) -> None:
    """Reconcile the provider only after checking how many paths would disappear."""
    tally = AdmissionTally()
    notes = list(read_page_group(group, data, tally))
    lost = previous.difference(note["path"] for note in notes)
    print(f"{group.provider}: {len(notes)} pages, {len(lost)} absent")
    if args.list:
        for name in sorted(lost):
            print(f"  would remove: {name}")
        return
    if len(lost) * 10 > len(previous) and not args.allow_shrink:
        raise ValueError(
            f"{group.provider} would lose over 10% of pages. Review --list before --allow-shrink"
        )
    connection = open_store(args.index)
    try:
        with connection:
            ingest_note_stream(connection, group.provider, notes)
    finally:
        connection.close()
