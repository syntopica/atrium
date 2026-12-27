"""Run every coherence check and report what the memory would answer from."""

from pathlib import Path
from typing import Any

from atrium.doctor.archive_freshness import archive_freshness
from atrium.doctor.archive_generation_freshness import archive_generation_freshness
from atrium.doctor.archive_schema_coherence import archive_schema_coherence
from atrium.doctor.entry_point_health import entry_point_health
from atrium.doctor.finding import Finding
from atrium.doctor.fts_consistency import fts_consistency
from atrium.doctor.index_coverage import index_coverage
from atrium.doctor.instance_resolution import instance_resolution
from atrium.doctor.memory_server_health import memory_server_health
from atrium.doctor.pages_pull_health import pages_pull_health
from atrium.doctor.pipeline_health import pipeline_health
from atrium.doctor.prompt_retrieval_health import prompt_retrieval_health
from atrium.doctor.read_archive_admissions import read_archive_admissions
from atrium.doctor.record_total_coherence import record_total_coherence
from atrium.doctor.refresh_health import refresh_health
from atrium.doctor.synthesis_coherence import synthesis_coherence
from atrium.doctor.synthesis_event_membership import synthesis_event_membership
from atrium.doctor.writer_freeze import writer_freeze
from atrium.state.freeze_sentinel_path import freeze_sentinel_path
from atrium.store.open_store import open_store


def run_doctor(
    index: Path,
    archive: Path,
    stamp: Path,
    registry: Path,
    inventory: dict[str, Any] | Finding | None = None,
) -> list[Finding]:
    """Check the whole chain, cheapest first.

    Order matters. A dead refresh or an unwritten archive explains every
    downstream number, so those are answered before anything reads four
    gigabytes to compare identifier sets. The entry points come first of all:
    an index nobody can reach makes every number under it academic.
    ``inventory`` (scribe output or a warning) means segment mode: the
    generation check replaces the checks that read the frozen v1 file.
    """
    findings = [
        entry_point_health(),
        instance_resolution(),
        prompt_retrieval_health(),
        archive_freshness(archive, selected_only=inventory is not None),
        refresh_health(stamp),
        pipeline_health(stamp),
        pages_pull_health(stamp),
        # Right after the refresh: a freeze is the usual reason it stopped.
        writer_freeze(freeze_sentinel_path()),
    ]
    server = memory_server_health(index.parent)
    if server is not None:
        findings.append(server)
    if not index.exists():
        # A computer that asks a server keeps no index on purpose.
        if server is not None:
            return findings
        findings.append(
            Finding(
                "index",
                "broken",
                "no index here; run `atrium ingest` first",
                {},
                code="index_missing",
            )
        )
        return findings
    if inventory is not None:
        # Segment mode. The v1 file stopped being written at the cutover, so
        # every check that streams it would compare the index against a frozen
        # world and report the conversations captured since as drift. What the
        # index must hold is what scribe delivered: the generation it was built
        # from and no pending deliveries, which ack-pending clears only for the
        # records an ingest carried exactly.
        connection = open_store(index, read_only=True)
        try:
            findings.append(record_total_coherence(connection))
            findings.append(fts_consistency(connection))
            findings.append(
                inventory
                if isinstance(inventory, Finding)
                else archive_generation_freshness(connection, inventory)
            )
        finally:
            connection.close()
        return findings
    if not archive.exists():
        return findings
    findings.append(archive_schema_coherence(archive))

    admissions = read_archive_admissions(archive)
    connection = open_store(index, read_only=True)
    try:
        findings.append(index_coverage(connection, admissions))
        findings.append(record_total_coherence(connection))
        findings.append(fts_consistency(connection))
    finally:
        connection.close()
    findings.append(synthesis_coherence(registry, admissions.all_ids))
    findings.append(synthesis_event_membership(archive, registry))
    return findings
