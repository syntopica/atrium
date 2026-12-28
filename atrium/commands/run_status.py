"""The `status` handler of the atrium CLI."""

from pathlib import Path

from atrium.commands.print_coverage import print_coverage
from atrium.commands.print_populations import print_populations
from atrium.sql.load_sql import load_sql
from atrium.store.open_store import open_store
from atrium.synthesize.default_registry import default_registry


def run_status(  # noqa: PLR0913 -- the CLI surface: each argument is one flag
    index: Path,
    archive: Path,
    stamp: Path,
    registry: Path | None = None,
    *,
    coverage: bool = False,
    publish: Path | None = None,
    as_json: bool = False,
    reader: dict[str, object] | None = None,
) -> int:
    """Show what the index holds -- and say loudly when it is answering stale.

    The archive sat frozen from 2026-08-27 while status printed healthy row
    counts and the index answered every query as if current. Row counts cannot
    show that; the ages below can, so they print on every status, not only in
    `doctor`.

    ``publish`` is the state directory to write ``status/refresh.json`` into,
    from the same open index, so the file and the printed lines agree.
    ``as_json`` adds offline reader diagnostics unless printing a published receipt.
    """
    import time

    from atrium.doctor.archive_freshness import archive_freshness
    from atrium.doctor.newest_content_gap import newest_content_gap
    from atrium.doctor.pages_pull_health import pages_pull_health
    from atrium.doctor.pipeline_health import pipeline_health
    from atrium.doctor.refresh_health import refresh_health
    from atrium.doctor.writer_freeze import writer_freeze
    from atrium.recall.project_coverage import project_coverage
    from atrium.state.freeze_sentinel_path import freeze_sentinel_path
    from atrium.status.indexed_synthesis_episodes import indexed_synthesis_episodes
    from atrium.status.publish_json_atomically import publish_json_atomically
    from atrium.status.refresh_status import refresh_status
    from atrium.status.status_file import status_file
    from atrium.store.read_excluded_conversations import read_excluded_conversations

    connection = open_store(index, read_only=True)
    records = connection.execute(load_sql("status/record_count")).fetchone()[0]
    providers = connection.execute(load_sql("status/provider_counts_by_size")).fetchall()
    build = dict(connection.execute(load_sql("store/read_build_metadata")))
    freshness = [
        archive_freshness(archive, selected_only=True),
        refresh_health(stamp),
        pipeline_health(stamp),
        pages_pull_health(stamp),
        writer_freeze(freeze_sentinel_path()),
        newest_content_gap(connection),
    ]
    indexed_episodes = indexed_synthesis_episodes(connection)
    excluded = read_excluded_conversations(connection)
    # Scanning every record for coverage costs ~44s against 1.1M rows, so the
    # hourly refresh does not pay for a number that moves by fractions of a
    # percent between runs. Ask for it when the question is being asked.
    project_memory = project_coverage(connection) if coverage else None
    document = None
    if publish is not None or as_json:
        document = refresh_status(
            connection,
            archive,
            stamp,
            registry if registry is not None else default_registry(),
            time.time(),
        )
    if document is not None and project_memory is not None:
        document["coverage"] = {
            key: project_memory[key] for key in ("floor", "projects", "covered")
        }
    if publish is not None and document is not None:
        publish_json_atomically(status_file(publish, "refresh"), document)
    connection.close()
    if as_json:
        import json

        if publish is None and document is not None and reader is not None:
            document["reader"] = reader
        print(json.dumps(document, sort_keys=True))
        return 0
    if reader is not None:
        print(
            f"  configured reader: {reader['configured']}, local index present, source age unknown"
        )
    print(f"  index: {index}")
    print(f"  built by: schema {build.get('schema')}, pipeline {build.get('pipeline')}")
    print(f"  records: {records:,}")
    for provider, count in providers:
        print(f"    {provider:<14} {count:>8,}")
    for finding in freshness:
        loud = {"ok": "", "warn": "  <- STALE", "broken": "  <- BROKEN"}[finding.severity]
        print(f"  {finding.summary}{loud}")
    if project_memory is not None:
        print_coverage(project_memory)
    print_populations(registry, indexed_episodes, excluded)
    return 0
