"""The document the refresh job publishes when it finishes."""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from atrium.doctor.newest_content_gap import newest_content_gap
from atrium.doctor.selected_archive import selected_archive
from atrium.sql.load_sql import load_sql
from atrium.status.freshness import freshness
from atrium.status.indexed_synthesis_episodes import indexed_synthesis_episodes
from atrium.status.iso_utc import iso_utc
from atrium.status.population_counts import population_counts
from atrium.status.read_pipeline_receipt import read_pipeline_receipt
from atrium.status.read_pull_refusals import read_pull_refusals
from atrium.status.refresh_stamp_time import refresh_stamp_time
from atrium.status.status_schema_version import STATUS_SCHEMA_VERSION
from atrium.store.read_excluded_conversations import read_excluded_conversations


def refresh_status(
    connection: sqlite3.Connection, archive: Path, stamp: Path, registry: Path, now: float
) -> dict[str, Any]:
    """Describe what the index holds and how old its inputs are, as counts and times.

    No record text, no paths: a dashboard stores and shows this document, so
    it carries only numbers, provider names, producer model names and instants.
    """
    by_source = dict(connection.execute(load_sql("status/provider_counts_by_name")))
    newest = newest_content_gap(connection, now).detail.get("newest_authored_at")
    authored = datetime.fromisoformat(newest.replace("Z", "+00:00")).timestamp() if newest else None
    selected = selected_archive(archive)
    stats = selected.stat() if selected is not None else None
    return {
        "schemaVersion": STATUS_SCHEMA_VERSION,
        "writtenAt": iso_utc(now),
        "records": {"total": sum(by_source.values()), "bySource": by_source},
        "archive": {
            **freshness(stats.st_mtime if stats else None, now),
            "exists": stats is not None,
            "bytes": stats.st_size if stats and selected == archive else None,
        },
        "refresh": freshness(refresh_stamp_time(stamp), now),
        "pipeline": read_pipeline_receipt(stamp),
        "refusedPulls": read_pull_refusals(stamp),
        "content": freshness(authored, now),
        "populations": population_counts(
            registry,
            indexed_synthesis_episodes(connection),
            read_excluded_conversations(connection),
        ),
    }
