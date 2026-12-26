"""The curation candidates screened from erased conversations."""

from collections.abc import Collection
from pathlib import Path

from atrium.curate.jsonl_rows import jsonl_rows
from atrium.curate.write_ledger import CANDIDATES, QUARANTINE


def erased_curation_candidates(
    curation: Path, conversation_ids: Collection[str]
) -> tuple[list[str], list[Path]]:
    """Return the ids of candidates with an erased source, and the unreadable ledgers.

    Reported, not removed: the candidate ledger is aligned row for row with its
    embedded matrix and every later curation file keys on these ids, so
    dropping lines here would corrupt the rest. The report names what a
    curation rebuild has to drop. A ledger that cannot be parsed could hold
    erased text under no id at all, so the caller discards it.
    """
    found: list[str] = []
    unreadable: list[Path] = []
    for name in (CANDIDATES, QUARANTINE):
        try:
            rows = jsonl_rows(curation / name)
        except (OSError, ValueError):
            unreadable.append(curation / name)
            continue
        for row in rows:
            sources = row.get("sources") or []
            if any(source.get("conversation_id") in conversation_ids for source in sources):
                found.append(str(row.get("candidate_id")))
    return found, unreadable
