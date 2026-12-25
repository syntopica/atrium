"""Which record of each episode the server serves."""

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from atrium.server.source_key_ids import source_key_ids
from atrium.synthesize.choose_served_records import choose_served_records
from atrium.synthesize.read_recipe_priority import read_recipe_priority


def choose_server_records(
    data: Path, records: Iterable[dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    """Choose as a computer does, among those of a source key when there is one."""
    records = list(records)
    priority = read_recipe_priority(data / "synthesis")
    sources = source_key_ids(data)
    of_source = [record for record in records if record.get("received_from") in sources]
    return choose_served_records(records, priority) | choose_served_records(of_source, priority)
