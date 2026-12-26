"""Notes in one provider, with ids relative to the whole instance."""

import unicodedata
from collections.abc import Iterator
from pathlib import Path

from atrium.ingest.admission_tally import AdmissionTally
from atrium.ingest.page_group import PageGroup
from atrium.ingest.read_notes import read_notes


def read_page_group(
    group: PageGroup, data: Path, tally: AdmissionTally
) -> Iterator[dict[str, str]]:
    """Read overlapping trees once, honoring their own repository's ignore rules."""
    for root in group.directories:
        if any(parent in group.directories for parent in root.parents):
            continue
        for note in read_notes(root, tally=tally, excluded_roots=group.excluded):
            note["path"] = unicodedata.normalize(
                "NFC", (root.relative_to(data) / note["path"]).as_posix()
            )
            yield note
